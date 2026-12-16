"""Canonical statement schema and provider field maps.

Providers translate their native labels into this schema. They do not fill
gaps with estimated operating results.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd

INCOME_ALIASES: dict[str, list[str]] = {
    "revenue": ["Total Revenue", "Operating Revenue", "Revenue", "totalRevenue", "TotalRevenue"],
    "cogs": ["Cost Of Revenue", "Cost of Revenue", "Reconciled Cost Of Revenue", "costOfRevenue", "CostOfRevenue"],
    "gross_profit": ["Gross Profit", "grossProfit", "GrossProfit"],
    "operating_expenses": ["Operating Expense", "Operating Expenses", "operatingExpenses", "Total Operating Expenses"],
    "ebitda": ["EBITDA", "Ebitda", "Normalized EBITDA", "ebitda"],
    "depreciation_amortisation": [
        "Reconciled Depreciation",
        "Depreciation And Amortization In Income Statement",
        "Depreciation Amortization Depletion",
        "Depreciation And Amortization",
        "depreciationAndAmortization",
    ],
    "ebit": ["EBIT", "Operating Income", "operatingIncome", "OperatingIncome"],
    "interest_expense": ["Interest Expense", "interestExpense", "InterestExpense"],
    "ebt": ["Pretax Income", "incomeBeforeTax", "Income Before Tax", "IncomeBeforeTax"],
    "tax_expense": ["Tax Provision", "incomeTaxExpense", "Tax Expense", "IncomeTaxExpense"],
    "net_income": ["Net Income", "Net Income Common Stockholders", "netIncome", "NetIncome"],
    "eps": ["Diluted EPS", "Basic EPS", "dilutedEPS", "DilutedEPS"],
    "diluted_shares": ["Diluted Average Shares", "dilutedAverageShares", "DilutedAverageShares"],
}

BALANCE_ALIASES: dict[str, list[str]] = {
    "cash": [
        "Cash And Cash Equivalents",
        "Cash Cash Equivalents And Short Term Investments",
        "cashAndCashEquivalents",
        "CashAndCashEquivalents",
    ],
    "accounts_receivable": ["Accounts Receivable", "Receivables", "netReceivables", "currentNetReceivables", "AccountsReceivable"],
    "inventory": ["Inventory", "inventory"],
    "current_assets": ["Current Assets", "totalCurrentAssets", "TotalCurrentAssets"],
    "net_ppe": ["Net PPE", "propertyPlantEquipmentNet", "Property Plant Equipment Net", "PropertyPlantEquipmentNet", "propertyPlantEquipment"],
    "total_assets": ["Total Assets", "totalAssets", "TotalAssets"],
    "accounts_payable": ["Accounts Payable", "Payables", "accountPayables", "currentAccountsPayable", "AccountsPayable"],
    "current_liabilities": ["Current Liabilities", "totalCurrentLiabilities", "TotalCurrentLiabilities"],
    "short_term_debt": [
        "Current Debt",
        "Short Term Debt",
        "Short Long Term Debt",
        "shortTermDebt",
        "ShortTermDebt",
        "Commercial Paper",
    ],
    "long_term_debt": ["Long Term Debt", "longTermDebt", "LongTermDebt"],
    "total_debt": ["Total Debt", "totalDebt", "TotalDebt"],
    "total_liabilities": [
        "Total Liabilities Net Minority Interest",
        "Total Liabilities",
        "totalLiabilities",
        "TotalLiabilities",
    ],
    "shareholders_equity": [
        "Stockholders Equity",
        "Common Stock Equity",
        "Total Stockholders Equity",
        "totalStockholdersEquity",
        "TotalStockholderEquity",
        "totalShareholderEquity",
        "Total Equity",
    ],
    "ordinary_shares": ["Ordinary Shares Number", "Share Issued", "commonStockSharesOutstanding", "OrdinarySharesNumber"],
}

CASHFLOW_ALIASES: dict[str, list[str]] = {
    "operating_cash_flow": ["Operating Cash Flow", "Total Cash From Operating Activities", "operatingCashFlow", "OperatingCashFlow"],
    "capex": ["Capital Expenditure", "capitalExpenditure", "CapitalExpenditure", "Investments In Property Plant And Equipment"],
    "free_cash_flow": ["Free Cash Flow", "freeCashFlow", "FreeCashFlow"],
    "investing_cash_flow": ["Investing Cash Flow", "Total Cashflows From Investing Activities", "Cash Flow From Continuing Investing Activities", "netCashUsedForInvestingActivites", "cashflowFromInvestment"],
    "financing_cash_flow": ["Financing Cash Flow", "Total Cash From Financing Activities", "Cash Flow From Continuing Financing Activities", "netCashUsedProvidedByFinancingActivities", "cashflowFromFinancing"],
    "change_in_cash": ["Changes In Cash", "Change In Cash And Cash Equivalents", "changeInCashAndCashEquivalents", "ChangeInCash", "netChangeInCash"],
    "depreciation_amortisation": ["Depreciation And Amortization", "Depreciation Amortization Depletion", "depreciationAndAmortization", "depreciationDepletionAndAmortization"],
    "dividends_paid": ["Cash Dividends Paid", "Common Stock Dividend Paid", "dividendsPaid", "PaymentOfDividends", "dividendPayout"],
}

LABELS = {
    "revenue": "Revenue",
    "cogs": "Cost of Goods Sold",
    "gross_profit": "Gross Profit",
    "operating_expenses": "Operating Expenses",
    "ebitda": "EBITDA",
    "depreciation_amortisation": "Depreciation and Amortisation",
    "ebit": "EBIT",
    "interest_expense": "Interest Expense",
    "ebt": "Profit Before Tax",
    "tax_expense": "Tax Expense",
    "net_income": "Net Income",
    "eps": "Earnings Per Share",
    "diluted_shares": "Diluted Average Shares",
    "cash": "Cash and Cash Equivalents",
    "accounts_receivable": "Accounts Receivable",
    "inventory": "Inventory",
    "current_assets": "Current Assets",
    "net_ppe": "Net PPE",
    "total_assets": "Total Assets",
    "accounts_payable": "Accounts Payable",
    "current_liabilities": "Current Liabilities",
    "short_term_debt": "Short-term Debt",
    "long_term_debt": "Long-term Debt",
    "total_debt": "Total Debt",
    "total_liabilities": "Total Liabilities",
    "shareholders_equity": "Shareholders' Equity",
    "ordinary_shares": "Ordinary Shares",
    "operating_cash_flow": "Operating Cash Flow",
    "capex": "Capital Expenditure",
    "free_cash_flow": "Free Cash Flow",
    "investing_cash_flow": "Investing Cash Flow",
    "financing_cash_flow": "Financing Cash Flow",
    "change_in_cash": "Change in Cash",
    "dividends_paid": "Dividends Paid",
}

POSITIVE_OUTFLOW = {"capex", "dividends_paid"}
POSITIVE_CHARGE = {"interest_expense", "depreciation_amortisation"}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def classify_company(sector: str | None, industry: str | None) -> str:
    text = f"{sector or ''} {industry or ''}".lower()
    if "bank" in text:
        return "bank"
    if any(token in text for token in ("insurance", "asset management", "capital markets", "credit services")):
        return "financial"
    return "operating"


def empty_statements(ticker: str, provider: str, period_type: str, currency: str | None, basis_note: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "provider": provider,
        "basis": "consolidated",
        "standalone_available": False,
        "standalone_reason": basis_note,
        "period_type": period_type,
        "currency": currency,
        "retrieved_at": utc_now(),
        "periods": [],
        "statements": {"income_statement": {}, "balance_sheet": {}, "cash_flow": {}},
        "notes": [],
        "demonstration": False,
    }


def frames_to_statements(
    income: pd.DataFrame | None,
    balance: pd.DataFrame | None,
    cashflow: pd.DataFrame | None,
    ticker: str,
    provider: str,
    period_type: str,
    currency: str | None,
    max_periods: int,
    standalone_reason: str,
) -> dict[str, Any]:
    frames = {
        "income_statement": income,
        "balance_sheet": balance,
        "cash_flow": cashflow,
    }
    alias_map = {
        "income_statement": INCOME_ALIASES,
        "balance_sheet": BALANCE_ALIASES,
        "cash_flow": CASHFLOW_ALIASES,
    }
    period_keys = _collect_periods(frames, max_periods)
    result = empty_statements(ticker, provider, period_type, currency, standalone_reason)
    result["periods"] = [
        {
            "period_end": key,
            "fiscal_year": int(key[:4]) if key[:4].isdigit() else None,
            "fiscal_label": _label(key, period_type),
        }
        for key in period_keys
    ]
    notes: list[str] = []
    for statement, aliases in alias_map.items():
        frame = frames[statement]
        for key, names in aliases.items():
            source_field, values = _extract(frame, names, period_keys)
            kind = "reported" if source_field else "unavailable"
            if key in POSITIVE_OUTFLOW and any(value is not None and value < 0 for value in values):
                values = [None if value is None else abs(value) for value in values]
                notes.append(f"{LABELS[key]} is stored as a positive cash outflow. The provider reported a negative sign.")
                kind = "reported"
            if key in POSITIVE_CHARGE and statement != "cash_flow" and any(value is not None and value < 0 for value in values):
                values = [None if value is None else abs(value) for value in values]
                notes.append(f"{LABELS[key]} is stored as a positive charge.")
            result["statements"][statement][key] = {
                "label": LABELS[key],
                "source_field": source_field,
                "kind": kind,
                "values": values,
            }
    _derive_missing(result, notes)
    _attach_shares(result)
    ebitda_field = (result["statements"]["income_statement"].get("ebitda") or {}).get("source_field") or ""
    if "normalized" in ebitda_field.lower():
        notes.append(
            "EBITDA is taken from the provider field Normalized EBITDA. It can differ from EBIT plus depreciation and amortisation."
        )
    result["notes"] = notes
    if len(period_keys) < (5 if period_type == "annual" else 1):
        notes.append(
            f"{len(period_keys)} {period_type} period(s) were returned by {provider}. "
            "Missing periods are not filled."
        )
    return result


def _collect_periods(frames: dict[str, pd.DataFrame | None], max_periods: int) -> list[str]:
    found: set[str] = set()
    for frame in frames.values():
        if frame is None or frame.empty:
            continue
        for column in frame.columns:
            found.add(_period_key(column))
    ordered = sorted(found)
    return ordered[-max_periods:]


def _period_key(column: Any) -> str:
    if hasattr(column, "date"):
        return column.date().isoformat()
    text = str(column)
    return text[:10]


def _label(period_end: str, period_type: str) -> str:
    year = period_end[:4]
    if period_type == "quarterly":
        month = int(period_end[5:7]) if len(period_end) >= 7 and period_end[5:7].isdigit() else 0
        quarter = (month - 1) // 3 + 1 if month else 0
        return f"Q{quarter} {year}" if quarter else period_end
    return f"FY{year}"


def _extract(frame: pd.DataFrame | None, names: list[str], periods: list[str]) -> tuple[str | None, list[float | None]]:
    if frame is None or frame.empty:
        return None, [None] * len(periods)
    lookup = {_normalise_label(str(index)): index for index in frame.index}
    chosen = None
    for name in names:
        if name in frame.index:
            chosen = name
            break
        folded = _normalise_label(name)
        if folded in lookup:
            chosen = lookup[folded]
            break
    if chosen is None:
        return None, [None] * len(periods)
    row = frame.loc[chosen]
    if isinstance(row, pd.DataFrame):
        row = row.iloc[0]
    values = []
    by_period = {_period_key(column): row[column] for column in frame.columns}
    for period in periods:
        values.append(_clean_number(by_period.get(period)))
    return str(chosen), values


def _normalise_label(value: str) -> str:
    return "".join(character.lower() for character in value if character.isalnum())


def _clean_number(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(number):
        return None
    return number


def _derive_missing(result: dict, notes: list[str]) -> None:
    income = result["statements"]["income_statement"]
    cash = result["statements"]["cash_flow"]
    balance = result["statements"]["balance_sheet"]
    revenue = income["revenue"]["values"]
    cogs = income["cogs"]["values"]
    gross = income["gross_profit"]["values"]
    for index, (rev, cost, profit) in enumerate(zip(revenue, cogs, gross)):
        if profit is None and rev is not None and cost is not None:
            gross[index] = rev - cost
            income["gross_profit"]["kind"] = "derived"
            income["gross_profit"]["source_field"] = "Revenue − Cost of Goods Sold"
    ebit = income["ebit"]["values"]
    ebitda = income["ebitda"]["values"]
    da = income["depreciation_amortisation"]["values"]
    cash_da = cash["depreciation_amortisation"]["values"]
    for index, value in enumerate(da):
        if value is None and index < len(cash_da) and cash_da[index] is not None:
            da[index] = abs(cash_da[index])
            income["depreciation_amortisation"]["kind"] = "derived"
            income["depreciation_amortisation"]["source_field"] = "Cash flow depreciation and amortisation"
    for index, (operating, charge, cash_profit) in enumerate(zip(ebit, da, ebitda)):
        if cash_profit is None and operating is not None and charge is not None:
            ebitda[index] = operating + charge
            income["ebitda"]["kind"] = "derived"
            income["ebitda"]["source_field"] = "EBIT + Depreciation and Amortisation"
        if operating is None and ebitda[index] is not None and charge is not None:
            ebit[index] = ebitda[index] - charge
            income["ebit"]["kind"] = "derived"
            income["ebit"]["source_field"] = "EBITDA − Depreciation and Amortisation"
    debt = balance["total_debt"]["values"]
    short = balance["short_term_debt"]["values"]
    long = balance["long_term_debt"]["values"]
    for index, total in enumerate(debt):
        if total is None:
            parts = [short[index] if index < len(short) else None, long[index] if index < len(long) else None]
            if any(part is not None for part in parts):
                debt[index] = sum(part or 0.0 for part in parts)
                balance["total_debt"]["kind"] = "derived"
                balance["total_debt"]["source_field"] = "Short-term Debt + Long-term Debt"
    cfo = cash["operating_cash_flow"]["values"]
    capex = cash["capex"]["values"]
    fcf = cash["free_cash_flow"]["values"]
    for index, free in enumerate(fcf):
        if free is None and index < len(cfo) and index < len(capex) and cfo[index] is not None and capex[index] is not None:
            fcf[index] = cfo[index] - capex[index]
            cash["free_cash_flow"]["kind"] = "derived"
            cash["free_cash_flow"]["source_field"] = "Operating Cash Flow − Capital Expenditure"
            notes.append("Free cash flow was derived as operating cash flow minus capital expenditure where the provider did not report it.")
    eps = income["eps"]["values"]
    shares = balance.get("ordinary_shares", {}).get("values") or []
    net_income = income["net_income"]["values"]
    if all(value is None for value in eps):
        for index, profit in enumerate(net_income):
            count = shares[index] if index < len(shares) else None
            if profit is not None and count:
                eps[index] = profit / count
                income["eps"]["kind"] = "derived"
                income["eps"]["source_field"] = "Net Income / Ordinary Shares"


def _attach_shares(result: dict) -> None:
    shares = result["statements"]["balance_sheet"].get("ordinary_shares", {}).get("values") or []
    diluted = result["statements"]["income_statement"].get("diluted_shares", {}).get("values") or []
    for index, period in enumerate(result["periods"]):
        ordinary = shares[index] if index < len(shares) else None
        diluted_value = diluted[index] if index < len(diluted) else None
        period["ordinary_shares"] = ordinary
        period["diluted_shares"] = diluted_value
        period["shares_basis"] = "ordinary_shares" if ordinary else ("diluted_average_shares" if diluted_value else None)
