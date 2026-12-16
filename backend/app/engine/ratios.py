"""Historical financial ratios.

Every ratio carries its formula. A missing input produces a null value and a
reason. Nothing is filled with zero to force a result.
"""

from __future__ import annotations

from typing import Any

from app.engine.formulas import FORMULAS
from app.engine.mathutil import div, num

BANK_NOT_MEANINGFUL = {
    "gross_margin",
    "ebitda_margin",
    "ebit_margin",
    "current_ratio",
    "quick_ratio",
    "cash_ratio",
    "inventory_turnover",
    "receivables_turnover",
    "payables_turnover",
    "interest_coverage",
    "net_debt_to_ebitda",
    "ev_ebitda",
    "ev_ebit",
    "roic",
}


def _values(statements: dict, statement: str, key: str) -> list[float | None]:
    block = (statements.get("statements") or {}).get(statement, {}).get(key) or {}
    return [num(value) for value in (block.get("values") or [])]


def _at(series: list[float | None], index: int) -> float | None:
    if index < 0 or index >= len(series):
        return None
    return series[index]


def _average(current: float | None, prior: float | None) -> tuple[float | None, str]:
    if current is None:
        return None, "missing"
    if prior is None:
        return current, "ending"
    return (current + prior) / 2, "average"


def compute_ratios(
    statements: dict,
    profile: dict | None = None,
    company_type: str = "operating",
    prices_by_period: dict[str, float] | None = None,
) -> dict[str, Any]:
    periods = statements.get("periods") or []
    income_keys = [
        "revenue",
        "cogs",
        "gross_profit",
        "ebitda",
        "ebit",
        "interest_expense",
        "ebt",
        "tax_expense",
        "net_income",
        "eps",
    ]
    balance_keys = [
        "cash",
        "accounts_receivable",
        "inventory",
        "current_assets",
        "current_liabilities",
        "total_assets",
        "accounts_payable",
        "short_term_debt",
        "long_term_debt",
        "total_debt",
        "shareholders_equity",
    ]
    data = {key: _values(statements, "income_statement", key) for key in income_keys}
    data.update({key: _values(statements, "balance_sheet", key) for key in balance_keys})

    count = len(periods)
    is_bank = company_type in {"bank", "financial"}
    profile = profile or {}
    market_cap = num(profile.get("market_cap"))
    enterprise_value = num(profile.get("enterprise_value"))
    share_price = num(profile.get("share_price"))
    prices_by_period = prices_by_period or {}

    catalog = [
        ("gross_margin", "Gross Margin", "profitability", "percent"),
        ("ebitda_margin", "EBITDA Margin", "profitability", "percent"),
        ("ebit_margin", "EBIT Margin", "profitability", "percent"),
        ("net_margin", "Net Profit Margin", "profitability", "percent"),
        ("roe", "Return on Equity", "profitability", "percent"),
        ("roa", "Return on Assets", "profitability", "percent"),
        ("roic", "Return on Invested Capital", "profitability", "percent"),
        ("current_ratio", "Current Ratio", "liquidity", "multiple"),
        ("quick_ratio", "Quick Ratio", "liquidity", "multiple"),
        ("cash_ratio", "Cash Ratio", "liquidity", "multiple"),
        ("debt_to_equity", "Debt to Equity", "leverage", "multiple"),
        ("net_debt_to_ebitda", "Net Debt / EBITDA", "leverage", "multiple"),
        ("interest_coverage", "Interest Coverage", "leverage", "multiple"),
        ("asset_turnover", "Asset Turnover", "efficiency", "multiple"),
        ("inventory_turnover", "Inventory Turnover", "efficiency", "multiple"),
        ("receivables_turnover", "Receivables Turnover", "efficiency", "multiple"),
        ("payables_turnover", "Payables Turnover", "efficiency", "multiple"),
        ("pe", "Price / Earnings", "valuation", "multiple"),
        ("pb", "Price / Book", "valuation", "multiple"),
        ("ev_ebitda", "EV / EBITDA", "valuation", "multiple"),
        ("ev_revenue", "EV / Revenue", "valuation", "multiple"),
        ("ev_ebit", "EV / EBIT", "valuation", "multiple"),
        ("price_to_sales", "Price / Sales", "valuation", "multiple"),
    ]

    ratios = []
    for key, label, category, unit in catalog:
        applicability = "applicable"
        reason = None
        if is_bank and key in BANK_NOT_MEANINGFUL:
            applicability = "not_meaningful"
            reason = (
                "This ratio is built for industrial and commercial companies. "
                "It is not a meaningful primary metric for a bank or similar financial institution."
            )
        series = []
        for index, period in enumerate(periods):
            point = _point(
                key,
                index,
                data,
                period,
                market_cap=market_cap,
                enterprise_value=enterprise_value,
                share_price=share_price,
                prices_by_period=prices_by_period,
                is_latest=index == count - 1,
            )
            series.append(point)
        latest = next((point for point in reversed(series) if point["value"] is not None), None)
        ratios.append(
            {
                "key": key,
                "label": label,
                "category": category,
                "formula": FORMULAS[key],
                "unit": unit,
                "applicability": applicability,
                "reason": reason,
                "series": series,
                "latest": None if latest is None else latest["value"],
                "latest_period_end": None if latest is None else latest["period_end"],
            }
        )

    return {
        "company_type": company_type,
        "industry_benchmark": {
            "available": False,
            "reason": "No industry-benchmark dataset is connected. Peer medians are calculated only in Comparable Analysis from retrieved peer filings.",
        },
        "ratios": ratios,
    }


def _debt(data: dict[str, list[float | None]], index: int) -> tuple[float | None, str]:
    total = _at(data["total_debt"], index)
    if total is not None:
        return total, "reported_total_debt"
    short = _at(data["short_term_debt"], index)
    long = _at(data["long_term_debt"], index)
    if short is None and long is None:
        return None, "missing"
    return (short or 0.0) + (long or 0.0), "sum_of_reported_components"


def _point(
    key: str,
    index: int,
    data: dict[str, list[float | None]],
    period: dict,
    market_cap: float | None,
    enterprise_value: float | None,
    share_price: float | None,
    prices_by_period: dict[str, float],
    is_latest: bool,
) -> dict[str, Any]:
    period_end = period.get("period_end")
    revenue = _at(data["revenue"], index)
    cogs = _at(data["cogs"], index)
    gross = _at(data["gross_profit"], index)
    if gross is None and revenue is not None and cogs is not None:
        gross = revenue - cogs
    ebitda = _at(data["ebitda"], index)
    ebit = _at(data["ebit"], index)
    interest = _at(data["interest_expense"], index)
    if interest is not None and interest < 0:
        interest = abs(interest)
    ebt = _at(data["ebt"], index)
    tax = _at(data["tax_expense"], index)
    net_income = _at(data["net_income"], index)
    cash = _at(data["cash"], index)
    receivables = _at(data["accounts_receivable"], index)
    inventory = _at(data["inventory"], index)
    current_assets = _at(data["current_assets"], index)
    current_liabilities = _at(data["current_liabilities"], index)
    assets = _at(data["total_assets"], index)
    payables = _at(data["accounts_payable"], index)
    equity = _at(data["shareholders_equity"], index)
    debt, debt_basis = _debt(data, index)

    value: float | None = None
    status = "ok"
    reason = None
    inputs: dict[str, Any] = {}
    denominator_basis = None

    if key == "gross_margin":
        value = div(gross, revenue)
        inputs = {"gross_profit": gross, "revenue": revenue}
    elif key == "ebitda_margin":
        value = div(ebitda, revenue)
        inputs = {"ebitda": ebitda, "revenue": revenue}
    elif key == "ebit_margin":
        value = div(ebit, revenue)
        inputs = {"ebit": ebit, "revenue": revenue}
    elif key == "net_margin":
        value = div(net_income, revenue)
        inputs = {"net_income": net_income, "revenue": revenue}
    elif key == "roe":
        prior = _at(data["shareholders_equity"], index - 1)
        base, denominator_basis = _average(equity, prior)
        value = div(net_income, base)
        inputs = {"net_income": net_income, "equity": equity, "prior_equity": prior, "denominator": base}
    elif key == "roa":
        prior = _at(data["total_assets"], index - 1)
        base, denominator_basis = _average(assets, prior)
        value = div(net_income, base)
        inputs = {"net_income": net_income, "assets": assets, "prior_assets": prior, "denominator": base}
    elif key == "roic":
        tax_rate = div(tax, ebt) if ebt is not None and ebt > 0 else None
        nopat = None if ebit is None or tax_rate is None else ebit * (1 - tax_rate)
        invested = None if equity is None or debt is None or cash is None else equity + debt - cash
        value = div(nopat, invested) if invested is not None and invested > 0 else None
        if invested is not None and invested <= 0:
            reason = "Invested capital is not positive, so ROIC is undefined."
        inputs = {"ebit": ebit, "tax_rate": tax_rate, "nopat": nopat, "equity": equity, "debt": debt, "cash": cash, "invested_capital": invested}
    elif key == "current_ratio":
        value = div(current_assets, current_liabilities)
        inputs = {"current_assets": current_assets, "current_liabilities": current_liabilities}
    elif key == "quick_ratio":
        if current_assets is None or inventory is None:
            value = None
            reason = "Quick ratio needs both current assets and inventory. Inventory was not assumed to be zero."
        else:
            value = div(current_assets - inventory, current_liabilities)
        inputs = {"current_assets": current_assets, "inventory": inventory, "current_liabilities": current_liabilities}
    elif key == "cash_ratio":
        value = div(cash, current_liabilities)
        inputs = {"cash": cash, "current_liabilities": current_liabilities}
    elif key == "debt_to_equity":
        value = div(debt, equity) if equity is not None and equity != 0 else None
        inputs = {"debt": debt, "debt_basis": debt_basis, "equity": equity}
    elif key == "net_debt_to_ebitda":
        net_debt = None if debt is None or cash is None else debt - cash
        if ebitda is not None and ebitda <= 0:
            reason = "EBITDA is not positive, so Net Debt / EBITDA is not reported."
            value = None
        else:
            value = div(net_debt, ebitda)
        inputs = {"debt": debt, "cash": cash, "net_debt": net_debt, "ebitda": ebitda}
    elif key == "interest_coverage":
        if interest is None or interest == 0:
            reason = "Interest expense is missing or zero, so coverage is not reported as infinite."
            value = None
        else:
            value = div(ebit, interest)
        inputs = {"ebit": ebit, "interest_expense": interest}
    elif key == "asset_turnover":
        prior = _at(data["total_assets"], index - 1)
        base, denominator_basis = _average(assets, prior)
        value = div(revenue, base)
        inputs = {"revenue": revenue, "assets": assets, "denominator": base}
    elif key == "inventory_turnover":
        prior = _at(data["inventory"], index - 1)
        base, denominator_basis = _average(inventory, prior)
        value = div(cogs, base)
        inputs = {"cogs": cogs, "inventory": inventory, "denominator": base}
    elif key == "receivables_turnover":
        prior = _at(data["accounts_receivable"], index - 1)
        base, denominator_basis = _average(receivables, prior)
        value = div(revenue, base)
        inputs = {"revenue": revenue, "accounts_receivable": receivables, "denominator": base}
    elif key == "payables_turnover":
        prior = _at(data["accounts_payable"], index - 1)
        base, denominator_basis = _average(payables, prior)
        value = div(cogs, base)
        inputs = {"cogs": cogs, "accounts_payable": payables, "denominator": base}
    else:
        value, status, reason, inputs = _valuation_point(
            key,
            is_latest,
            period_end,
            revenue,
            ebitda,
            ebit,
            net_income,
            equity,
            debt,
            cash,
            market_cap,
            enterprise_value,
            share_price,
            prices_by_period,
            period,
        )

    if value is None and status == "ok":
        status = "unavailable"
        reason = reason or "A required input was not reported for this period."
    return {
        "period_end": period_end,
        "fiscal_label": period.get("fiscal_label"),
        "value": value,
        "status": status,
        "reason": reason,
        "denominator_basis": denominator_basis,
        "inputs": inputs,
        "kind": "derived" if value is not None else "unavailable",
    }


def _valuation_point(
    key: str,
    is_latest: bool,
    period_end: str | None,
    revenue: float | None,
    ebitda: float | None,
    ebit: float | None,
    net_income: float | None,
    equity: float | None,
    debt: float | None,
    cash: float | None,
    market_cap: float | None,
    enterprise_value: float | None,
    share_price: float | None,
    prices_by_period: dict[str, float],
    period: dict,
) -> tuple[float | None, str, str | None, dict]:
    shares = num(period.get("ordinary_shares"))
    historical_price = num(prices_by_period.get(period_end or ""))
    historical_cap = None
    cap_basis = None
    if shares is not None and historical_price is not None and shares > 0:
        historical_cap = historical_price * shares
        cap_basis = "period_end_price_times_reported_shares"
    if is_latest and market_cap is not None:
        cap = market_cap
        cap_basis = "current_vendor_market_cap"
        ev = enterprise_value
        ev_basis = "vendor" if enterprise_value is not None else None
        if ev is None and debt is not None and cash is not None and market_cap is not None:
            ev = market_cap + debt - cash
            ev_basis = "market_cap_plus_book_debt_minus_cash"
    elif historical_cap is not None:
        cap = historical_cap
        ev = None
        ev_basis = None
        if debt is not None and cash is not None:
            ev = historical_cap + debt - cash
            ev_basis = "historical_market_cap_plus_book_debt_minus_cash"
    else:
        return None, "unavailable", "No share price and share count were available to derive a multiple for this period.", {}

    note = None
    if is_latest and cap_basis == "current_vendor_market_cap":
        note = "Trailing multiple: the market value is current and the earnings or book value are from the stated reporting period."

    if key == "pe":
        if net_income is not None and net_income <= 0:
            return None, "unavailable", "Net income is not positive, so P/E is not reported.", {"market_cap": cap, "net_income": net_income}
        value = div(cap, net_income)
    elif key == "pb":
        value = div(cap, equity) if equity is not None and equity > 0 else None
        if equity is not None and equity <= 0:
            return None, "unavailable", "Book equity is not positive, so P/B is not reported.", {"market_cap": cap, "equity": equity}
    elif key == "price_to_sales":
        value = div(cap, revenue)
    elif key == "ev_ebitda":
        if ebitda is not None and ebitda <= 0:
            return None, "unavailable", "EBITDA is not positive, so EV/EBITDA is not reported.", {"enterprise_value": ev, "ebitda": ebitda}
        value = div(ev, ebitda)
    elif key == "ev_revenue":
        value = div(ev, revenue)
    elif key == "ev_ebit":
        if ebit is not None and ebit <= 0:
            return None, "unavailable", "EBIT is not positive, so EV/EBIT is not reported.", {"enterprise_value": ev, "ebit": ebit}
        value = div(ev, ebit)
    else:
        value = None

    inputs = {
        "market_cap": cap,
        "market_cap_basis": cap_basis,
        "enterprise_value": ev,
        "enterprise_value_basis": ev_basis,
        "share_price": share_price if is_latest else historical_price,
        "note": note,
    }
    if value is None:
        return None, "unavailable", "A required input was not reported for this multiple.", inputs
    return value, "ok", note, inputs
