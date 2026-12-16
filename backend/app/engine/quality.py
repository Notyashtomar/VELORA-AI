"""Data-quality scoring from retrieved statements. The score does not invent missing lines."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from app.engine.mathutil import num

INCOME = ["revenue", "cogs", "gross_profit", "ebitda", "depreciation_amortisation", "ebit", "interest_expense", "ebt", "tax_expense", "net_income", "eps"]
BALANCE = ["cash", "accounts_receivable", "inventory", "current_assets", "total_assets", "accounts_payable", "short_term_debt", "long_term_debt", "total_debt", "total_liabilities", "shareholders_equity"]
CASH = ["operating_cash_flow", "capex", "free_cash_flow", "investing_cash_flow", "financing_cash_flow", "change_in_cash"]
BANK_OPTIONAL = {"cogs", "gross_profit", "inventory", "ebitda", "depreciation_amortisation"}


def assess_quality(statements: dict, profile: dict | None = None, company_type: str = "operating") -> dict[str, Any]:
    profile = profile or {}
    periods = statements.get("periods") or []
    optional = BANK_OPTIONAL if company_type == "bank" else set()
    groups = {
        "income_statement": [key for key in INCOME if key not in optional],
        "balance_sheet": [key for key in BALANCE if key not in optional],
        "cash_flow": CASH,
    }
    present = 0
    total = 0
    missing: list[str] = []
    for statement, keys in groups.items():
        for key in keys:
            values = ((statements.get("statements") or {}).get(statement, {}).get(key) or {}).get("values") or []
            for index in range(len(periods)):
                total += 1
                value = values[index] if index < len(values) else None
                if num(value) is None:
                    missing.append(f"{statement}.{key}.{periods[index].get('fiscal_label')}")
                else:
                    present += 1
    coverage = present / total if total else 0.0

    issues: list[str] = []
    balance_ok = True
    if periods:
        latest = len(periods) - 1
        assets = _at(statements, "balance_sheet", "total_assets", latest)
        liabilities = _at(statements, "balance_sheet", "total_liabilities", latest)
        equity = _at(statements, "balance_sheet", "shareholders_equity", latest)
        if None not in (assets, liabilities, equity) and assets:
            gap = abs(assets - liabilities - equity) / abs(assets)
            if gap > 0.01:
                balance_ok = False
                issues.append(f"Latest reported assets differ from liabilities plus equity by {gap:.1%} of assets.")
        age_days = _age_days(periods[-1].get("period_end"))
        if age_days is None:
            issues.append("The latest reporting date could not be read.")
        elif age_days > 540:
            issues.append(f"The latest annual period ended {age_days} days ago.")
    else:
        age_days = None
        issues.append("No statement periods were retrieved.")

    if not statements.get("currency"):
        issues.append("Reporting currency was not provided.")
    if len(periods) < 5:
        issues.append(f"{len(periods)} annual period(s) were returned. Five were requested.")
    if profile.get("share_price") is None:
        issues.append("A current share price was not retrieved.")
    if statements.get("basis") != "consolidated":
        issues.append("The statement basis is not marked consolidated.")
    if not statements.get("standalone_available", False):
        issues.append(statements.get("standalone_reason") or "Standalone statements were not returned by the provider.")

    score = 100 * coverage
    if not balance_ok:
        score -= 15
    if not periods or (age_days is not None and age_days > 540):
        score -= 10
    if not statements.get("currency"):
        score -= 5
    if profile.get("share_price") is None:
        score -= 5
    score = max(0, min(100, round(score)))
    if score >= 90:
        grade = "High"
    elif score >= 75:
        grade = "Good"
    elif score >= 60:
        grade = "Fair"
    elif score >= 40:
        grade = "Limited"
    else:
        grade = "Poor"

    return {
        "score": score,
        "grade": grade,
        "coverage": coverage,
        "periods": len(periods),
        "periods_requested": 5,
        "latest_period_end": periods[-1].get("period_end") if periods else None,
        "age_days": age_days,
        "currency": statements.get("currency"),
        "basis": statements.get("basis"),
        "provider": statements.get("provider"),
        "retrieved_at": statements.get("retrieved_at"),
        "balance_sheet_articulates": balance_ok,
        "issues": issues,
        "missing_count": len(missing),
        "missing_sample": missing[:12],
    }


def _at(statements: dict, statement: str, key: str, index: int) -> float | None:
    values = ((statements.get("statements") or {}).get(statement, {}).get(key) or {}).get("values") or []
    if index >= len(values):
        return None
    return num(values[index])


def _age_days(period_end: str | None) -> int | None:
    if not period_end:
        return None
    try:
        ended = datetime.fromisoformat(period_end).date()
    except ValueError:
        try:
            ended = date.fromisoformat(period_end[:10])
        except ValueError:
            return None
    return (date.today() - ended).days
