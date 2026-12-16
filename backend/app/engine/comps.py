"""Trading comparable analysis.

Peer statistics exclude the target. Absolute currency amounts are not averaged
across mixed currencies. Dimensionless multiples are.
"""

from __future__ import annotations

from typing import Any

from app.engine.formulas import FORMULAS
from app.engine.mathutil import div, mean, median, num


MULTIPLES = (
    ("pe", "P/E", "net_income", "equity"),
    ("pb", "P/B", "equity", "equity"),
    ("ev_ebitda", "EV/EBITDA", "ebitda", "enterprise"),
    ("ev_revenue", "EV/Revenue", "revenue", "enterprise"),
    ("ev_ebit", "EV/EBIT", "ebit", "enterprise"),
    ("price_to_sales", "Price / Sales", "revenue", "equity"),
)


def company_row(raw: dict[str, Any]) -> dict[str, Any]:
    """Build one comps row. Reported and derived fields stay labeled."""
    revenue = num(raw.get("revenue"))
    ebitda = num(raw.get("ebitda"))
    ebit = num(raw.get("ebit"))
    net_income = num(raw.get("net_income"))
    equity = num(raw.get("equity"))
    cash = num(raw.get("cash"))
    debt = num(raw.get("total_debt"))
    market_cap = num(raw.get("market_cap"))
    vendor_ev = num(raw.get("enterprise_value"))
    net_debt = None if debt is None or cash is None else debt - cash
    if vendor_ev is not None:
        enterprise_value = vendor_ev
        ev_kind = "vendor"
    elif market_cap is not None and net_debt is not None:
        enterprise_value = market_cap + net_debt
        ev_kind = "derived"
    else:
        enterprise_value = None
        ev_kind = "unavailable"

    values = {
        "pe": _multiple(market_cap, net_income, positive_only=True),
        "pb": _multiple(market_cap, equity, positive_only=True),
        "ev_ebitda": _multiple(enterprise_value, ebitda, positive_only=True),
        "ev_revenue": _multiple(enterprise_value, revenue, positive_only=False),
        "ev_ebit": _multiple(enterprise_value, ebit, positive_only=True),
        "price_to_sales": _multiple(market_cap, revenue, positive_only=False),
    }
    return {
        "ticker": raw.get("ticker"),
        "name": raw.get("name"),
        "sector": raw.get("sector"),
        "industry": raw.get("industry"),
        "currency": raw.get("currency"),
        "company_type": raw.get("company_type") or "operating",
        "period_end": raw.get("period_end"),
        "market_cap": _field(market_cap, "vendor" if market_cap is not None else "unavailable"),
        "enterprise_value": _field(enterprise_value, ev_kind),
        "revenue": _field(revenue, raw.get("revenue_kind") or ("reported" if revenue is not None else "unavailable")),
        "ebitda": _field(ebitda, raw.get("ebitda_kind") or ("reported" if ebitda is not None else "unavailable")),
        "ebit": _field(ebit, raw.get("ebit_kind") or ("reported" if ebit is not None else "unavailable")),
        "net_income": _field(net_income, raw.get("net_income_kind") or ("reported" if net_income is not None else "unavailable")),
        "equity": _field(equity, "reported" if equity is not None else "unavailable"),
        "net_debt": _field(net_debt, "derived" if net_debt is not None else "unavailable"),
        "multiples": values,
        "error": raw.get("error"),
    }


def _field(value: float | None, kind: str) -> dict[str, Any]:
    return {"value": value, "kind": kind if value is not None else "unavailable"}


def _multiple(numerator: float | None, denominator: float | None, positive_only: bool) -> dict[str, Any]:
    if numerator is None or denominator is None:
        return {"value": None, "kind": "unavailable", "reason": "A required input was not retrieved."}
    if positive_only and denominator <= 0:
        return {"value": None, "kind": "unavailable", "reason": "The denominator is not positive, so the multiple is not reported."}
    if not positive_only and denominator == 0:
        return {"value": None, "kind": "unavailable", "reason": "The denominator is zero."}
    return {"value": numerator / denominator, "kind": "derived", "reason": None, "formula": None}


def analyse_comps(target: dict[str, Any], peers: list[dict[str, Any]]) -> dict[str, Any]:
    target_row = company_row(target)
    peer_rows = [company_row(peer) for peer in peers]
    warnings: list[str] = []
    excluded: list[dict[str, str]] = []
    usable: list[dict[str, Any]] = []
    target_type = target_row["company_type"]
    target_sector = (target_row.get("sector") or "").strip().lower()

    for row in peer_rows:
        if row.get("error"):
            excluded.append({"ticker": row.get("ticker") or "", "reason": row["error"]})
            continue
        if target_type == "bank" and row["company_type"] != "bank":
            excluded.append({"ticker": row["ticker"], "reason": "Excluded because the target is a bank and this peer is not."})
            continue
        if target_type != "bank" and row["company_type"] == "bank":
            excluded.append({"ticker": row["ticker"], "reason": "Excluded because a bank is not a trading comparable for a non-bank target."})
            continue
        if target_sector and row.get("sector") and row["sector"].strip().lower() != target_sector:
            warnings.append(
                f"{row['ticker']} is in {row['sector']}, while the target is in {target_row.get('sector')}. "
                "It remains in the set because it was selected, but the businesses may not be comparable."
            )
        usable.append(row)

    currencies = {row["currency"] for row in usable if row.get("currency")}
    if target_row.get("currency"):
        currencies.add(target_row["currency"])
    if len(currencies) > 1:
        warnings.append(
            "This set mixes currencies. Absolute amounts are not aggregated. "
            "Means and medians are shown only for dimensionless multiples, which use each company's own currency in both the numerator and the denominator."
        )
    if target_type == "bank":
        warnings.append(
            "The target is a financial institution. EV/EBITDA and EV/EBIT are not treated as meaningful. P/E and P/B are shown with that limitation."
        )
    if len(usable) < 2:
        warnings.append("Fewer than two usable peers are in the set. A median from a very small set is weak evidence.")

    suppressed = {"ev_ebitda", "ev_ebit", "ev_revenue"} if target_type == "bank" else set()
    statistics = {}
    for key, label, _basis, _bridge in MULTIPLES:
        if key in suppressed:
            statistics[key] = {"label": label, "formula": FORMULAS[key], "status": "not_meaningful", "count": 0}
            continue
        observations = [row["multiples"][key]["value"] for row in usable if row["multiples"][key]["value"] is not None]
        statistics[key] = {
            "label": label,
            "formula": FORMULAS[key],
            "status": "ok" if observations else "unavailable",
            "count": len(observations),
            "mean": mean(observations),
            "median": median(observations),
            "min": min(observations) if observations else None,
            "max": max(observations) if observations else None,
        }

    implied = _implied(target_row, statistics, suppressed)
    return {
        "target": target_row,
        "peers": peer_rows,
        "usable_peers": [row["ticker"] for row in usable],
        "excluded": excluded,
        "statistics": statistics,
        "implied": implied,
        "warnings": warnings,
        "note": "Peer statistics exclude the target. Implied values apply the peer median to the target's own reported metric.",
    }


def _implied(target: dict, statistics: dict, suppressed: set[str]) -> list[dict[str, Any]]:
    methods = []
    net_debt = target["net_debt"]["value"]
    for key, label, basis_name, bridge in MULTIPLES:
        if key in suppressed:
            methods.append({"method": key, "label": label, "status": "not_meaningful", "reason": "Not used for a bank."})
            continue
        stat = statistics.get(key) or {}
        median_value = stat.get("median")
        basis = target.get(basis_name, {}).get("value") if basis_name != "equity" else target["equity"]["value"]
        if basis_name == "net_income":
            basis = target["net_income"]["value"]
        if basis_name == "ebitda":
            basis = target["ebitda"]["value"]
        if basis_name == "ebit":
            basis = target["ebit"]["value"]
        if basis_name == "revenue":
            basis = target["revenue"]["value"]
        if basis_name == "equity":
            basis = target["equity"]["value"]
        if median_value is None or basis is None:
            methods.append({"method": key, "label": label, "status": "unavailable", "reason": "The peer median or the target metric is unavailable."})
            continue
        if bridge == "enterprise":
            enterprise_value = median_value * basis
            if net_debt is None:
                methods.append({
                    "method": key,
                    "label": label,
                    "status": "partial",
                    "peer_median": median_value,
                    "target_metric": basis,
                    "enterprise_value": enterprise_value,
                    "equity_value": None,
                    "reason": "Net debt is unavailable, so the enterprise value was not bridged to equity.",
                })
                continue
            equity_value = enterprise_value - net_debt
        else:
            enterprise_value = None
            equity_value = median_value * basis
        methods.append({
            "method": key,
            "label": label,
            "status": "ok",
            "peer_median": median_value,
            "target_metric": basis,
            "target_metric_kind": "reported_or_derived",
            "enterprise_value": enterprise_value,
            "equity_value": equity_value,
            "kind": "derived",
        })
    return methods
