"""Assumption construction.

Derived drivers come only from reported history. Where history cannot support
a driver, the field stays empty or is marked as an editable default. Defaults
are never described as reported figures.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.stats import linregress

from app.engine.mathutil import div, num
from app.engine.model import prepare_base
from app.engine.scenarios import DEFAULT_PRESETS

HORIZON = 5


def derive_assumptions(statements: dict, market: dict | None = None) -> dict[str, Any]:
    market = market or {}
    periods = statements.get("periods") or []
    revenues = _series(statements, "income_statement", "revenue")
    clean_revenue = [value for value in revenues if value is not None and value > 0]
    provenance: dict[str, Any] = {}
    warnings: list[str] = []

    cagr = _cagr(clean_revenue)
    yoy = _yoy(revenues)
    trend, r_squared = _trend(clean_revenue)
    if cagr is not None:
        method = "cagr"
        growth_value = cagr
        provenance["revenue_growth"] = "derived_from_history"
    elif yoy is not None:
        method = "historical_growth"
        growth_value = yoy
        provenance["revenue_growth"] = "derived_from_history"
    elif trend is not None:
        method = "trend"
        growth_value = trend
        provenance["revenue_growth"] = "derived_from_history"
    else:
        method = "user"
        growth_value = None
        provenance["revenue_growth"] = "required"
        warnings.append("Revenue growth could not be derived. Enter a growth rate for each forecast year.")

    base = prepare_base(statements)
    gross_margin = None
    ebitda_margin = None
    da_pct = None
    capex_pct = None
    tax_rate = None
    dso = None
    dio = None
    dpo = None
    payout = None
    interest_rate = None

    if base.get("ok"):
        gross_margin = div(base.get("gross_profit"), base.get("revenue"))
        ebitda_margin = div(base.get("ebitda"), base.get("revenue"))
        if base.get("da_reported") and base.get("revenue"):
            da_pct = div(base.get("da"), base.get("revenue"))
        capex_pct = div(base.get("capex"), base.get("revenue")) if base.get("capex") is not None and base.get("capex", 0) >= 0 else None
        if base.get("ebt") and base["ebt"] > 0 and base.get("tax") is not None:
            tax_rate = base["tax"] / base["ebt"]
        if base["identified"]["accounts_receivable"] and base.get("revenue"):
            dso = base["ar"] / base["revenue"] * 365
        if base["identified"]["inventory"] and base.get("cogs") and base["cogs"] > 0:
            dio = base["inventory"] / base["cogs"] * 365
        if base["identified"]["accounts_payable"] and base.get("cogs") and base["cogs"] > 0:
            dpo = base["ap"] / base["cogs"] * 365
        if base.get("dividends") is not None and base.get("net_income") and base["net_income"] > 0 and base["dividends"] >= 0:
            payout = base["dividends"] / base["net_income"]
        if base["debt"] > 0 and base.get("interest_expense") is not None:
            interest_rate = base["interest_expense"] / base["debt"]

    def mark(key: str, value: float | None, derived_label: str = "derived_from_history") -> None:
        provenance[key] = derived_label if value is not None else "required"

    mark("gross_margin", gross_margin)
    mark("ebitda_margin", ebitda_margin)
    mark("da_pct_sales", da_pct)
    mark("capex_pct_sales", capex_pct)
    mark("tax_rate", tax_rate)
    mark("dso", dso)
    mark("dio", dio)
    mark("dpo", dpo)
    if payout is None:
        payout = 0.0
        provenance["payout"] = "assumption_default"
        warnings.append("Dividend payout could not be derived and is set to 0%. This is an assumption, not a stated dividend policy.")
    else:
        provenance["payout"] = "derived_from_history"
    if interest_rate is None and base.get("ok") and base.get("debt", 0) == 0:
        interest_rate = 0.0
        provenance["interest_rate"] = "assumption_default"
    else:
        mark("interest_rate", interest_rate)

    risk_free = num(market.get("risk_free_rate"))
    beta = num(market.get("beta"))
    provenance["risk_free_rate"] = market.get("risk_free_provenance") or ("market_data" if risk_free is not None else "required")
    provenance["beta"] = market.get("beta_provenance") or ("market_data" if beta is not None else "required")
    provenance["equity_risk_premium"] = "assumption_default"
    provenance["terminal_growth"] = "assumption_default"
    provenance["terminal_method"] = "assumption_default"
    warnings.append("Equity risk premium is an editable assumption of 5.0%. It was not retrieved from a market-data vendor.")
    warnings.append("Terminal growth is an editable assumption of 2.5%. It is not a reported figure. Gordon growth is used unless you select an exit multiple.")

    assumptions = {
        "horizon": HORIZON,
        "forecast_method": method,
        "revenue_growth": _fill(growth_value),
        "gross_margin": _fill(gross_margin),
        "ebitda_margin": _fill(ebitda_margin),
        "da_pct_sales": _fill(da_pct),
        "capex_pct_sales": _fill(capex_pct),
        "tax_rate": _fill(tax_rate),
        "dso": _fill(dso),
        "dio": _fill(dio),
        "dpo": _fill(dpo),
        "payout": _fill(payout),
        "debt_repayment": _fill(0.0),
        "new_debt": _fill(0.0),
        "interest_rate": interest_rate,
        "min_cash": 0.0,
        "risk_free_rate": risk_free,
        "beta": beta,
        "equity_risk_premium": 0.05,
        "cost_of_debt": interest_rate,
        "wacc_tax_rate": tax_rate,
        "equity_weight": None,
        "debt_weight": None,
        "wacc_override": None,
        "terminal_method": "gordon",
        "terminal_growth": 0.025,
        "exit_multiple": None,
        "exit_metric": "ebitda",
        "mid_year": False,
        "share_count": num(market.get("shares_outstanding")),
        "scenarios": {name: dict(spec) for name, spec in DEFAULT_PRESETS.items()},
        "peers": list(market.get("peer_suggestions") or []),
        "segments_available": False,
    }
    provenance["debt_repayment"] = "assumption_default"
    provenance["new_debt"] = "assumption_default"
    provenance["min_cash"] = "assumption_default"
    provenance["cost_of_debt"] = provenance.get("interest_rate")
    provenance["share_count"] = "market_data" if assumptions["share_count"] else "required"
    if r_squared is not None:
        provenance["trend_r_squared"] = r_squared
        if method == "trend" and r_squared < 0.3:
            warnings.append("The revenue trend fit is weak (R² below 0.30). Review the growth rate before using it.")

    statistics = {
        "cagr": cagr,
        "last_yoy": yoy,
        "trend_growth": trend,
        "trend_r_squared": r_squared,
        "observations": len(clean_revenue),
        "periods": [period.get("fiscal_label") for period in periods],
    }
    return {"assumptions": assumptions, "provenance": provenance, "warnings": warnings, "statistics": statistics, "base_ready": bool(base.get("ok")), "base_missing": base.get("missing") or []}


def apply_forecast_method(assumptions: dict, statistics: dict) -> dict:
    method = assumptions.get("forecast_method") or "cagr"
    updated = dict(assumptions)
    if method == "user":
        return updated
    value = {"cagr": statistics.get("cagr"), "historical_growth": statistics.get("last_yoy"), "trend": statistics.get("trend_growth")}.get(method)
    if method == "segment":
        updated["segment_status"] = "unavailable"
        updated["segment_reason"] = "Segment revenue was not returned by the connected provider, so a segment build cannot be run."
        return updated
    if value is None:
        updated["forecast_method_status"] = "unavailable"
        return updated
    updated["revenue_growth"] = _fill(value)
    return updated


def merge_assumptions(base: dict, overrides: dict | None) -> dict:
    if not overrides:
        return base
    merged = dict(base)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            nested = dict(merged[key])
            nested.update(value)
            merged[key] = nested
        else:
            merged[key] = value
    return merged


def _series(statements: dict, statement: str, key: str) -> list[float | None]:
    block = (statements.get("statements") or {}).get(statement, {}).get(key) or {}
    return [num(value) for value in (block.get("values") or [])]


def _fill(value: float | None) -> list[float | None]:
    return [value for _ in range(HORIZON)]


def _cagr(values: list[float]) -> float | None:
    if len(values) < 2 or values[0] <= 0 or values[-1] <= 0:
        return None
    years = len(values) - 1
    return (values[-1] / values[0]) ** (1 / years) - 1


def _yoy(values: list[float | None]) -> float | None:
    usable = [(index, value) for index, value in enumerate(values) if value is not None]
    if len(usable) < 2:
        return None
    previous = usable[-2][1]
    current = usable[-1][1]
    if previous is None or current is None or previous <= 0:
        return None
    return current / previous - 1


def _trend(values: list[float]) -> tuple[float | None, float | None]:
    if len(values) < 3 or any(value <= 0 for value in values):
        return None, None
    x_values = np.arange(len(values), dtype=float)
    y_values = np.array(values, dtype=float)
    fitted = linregress(x_values, y_values)
    next_fitted = fitted.intercept + fitted.slope * len(values)
    if y_values[-1] == 0 or next_fitted <= 0:
        return None, float(fitted.rvalue**2)
    return float(next_fitted / y_values[-1] - 1), float(fitted.rvalue**2)
