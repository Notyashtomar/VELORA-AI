"""Offline demonstration company.

DEMO is a fictional industrial company used to exercise the model without a
network connection. It is not a filing and must not be presented as one.
"""

from __future__ import annotations

from app.data.canonical import LABELS, empty_statements


def _line(label: str, values: list[float | None], source: str = "demonstration dataset") -> dict:
    return {"label": label, "source_field": source, "kind": "demonstration", "values": values}


def demo_statements(period_type: str = "annual") -> dict:
    if period_type == "quarterly":
        result = empty_statements(
            "DEMO",
            "demonstration",
            "quarterly",
            "USD",
            "Standalone statements are not part of the demonstration dataset.",
        )
        result["demonstration"] = True
        result["notes"] = ["Quarterly demonstration periods are not provided. Annual demonstration periods are available."]
        return result

    years = [2021, 2022, 2023, 2024]
    result = empty_statements(
        "DEMO",
        "demonstration",
        "annual",
        "USD",
        "Standalone statements are not part of the demonstration dataset. Only a labeled consolidated illustration is available.",
    )
    result["demonstration"] = True
    result["periods"] = [
        {
            "period_end": f"{year}-12-31",
            "fiscal_year": year,
            "fiscal_label": f"FY{year}",
            "ordinary_shares": 10.0,
            "diluted_shares": 10.0,
            "shares_basis": "ordinary_shares",
        }
        for year in years
    ]
    income = {
        "revenue": [640.0, 700.0, 800.0, 1000.0],
        "cogs": [384.0, 420.0, 480.0, 580.0],
        "gross_profit": [256.0, 280.0, 320.0, 420.0],
        "operating_expenses": [128.0, 140.0, 160.0, 210.0],
        "ebitda": [128.0, 140.0, 160.0, 210.0],
        "depreciation_amortisation": [16.0, 18.0, 20.0, 25.0],
        "ebit": [112.0, 122.0, 140.0, 185.0],
        "interest_expense": [5.0, 5.0, 5.0, 6.0],
        "ebt": [107.0, 117.0, 135.0, 179.0],
        "tax_expense": [21.4, 23.4, 27.0, 35.8],
        "net_income": [85.6, 93.6, 108.0, 143.2],
        "eps": [8.56, 9.36, 10.8, 14.32],
        "diluted_shares": [10.0, 10.0, 10.0, 10.0],
    }
    balance = {
        "cash": [70.0, 80.0, 100.0, 130.0],
        "accounts_receivable": [40.0, 45.0, 50.0, 70.0],
        "inventory": [30.0, 35.0, 40.0, 50.0],
        "current_assets": [150.0, 170.0, 210.0, 270.0],
        "net_ppe": [160.0, 180.0, 200.0, 230.0],
        "total_assets": [340.0, 380.0, 430.0, 520.0],
        "accounts_payable": [22.0, 25.0, 30.0, 40.0],
        "current_liabilities": [40.0, 45.0, 55.0, 70.0],
        "short_term_debt": [10.0, 10.0, 10.0, 10.0],
        "long_term_debt": [80.0, 90.0, 90.0, 90.0],
        "total_debt": [90.0, 100.0, 100.0, 100.0],
        "total_liabilities": [140.0, 155.0, 160.0, 170.0],
        "shareholders_equity": [200.0, 225.0, 270.0, 350.0],
        "ordinary_shares": [10.0, 10.0, 10.0, 10.0],
    }
    # 2024 cash bridge: 100 + 160 - 55 - 75 = 130. Earlier years follow the same identity.
    cash = {
        "operating_cash_flow": [110.0, 120.0, 140.0, 160.0],
        "capex": [36.0, 38.0, 40.0, 55.0],
        "free_cash_flow": [74.0, 82.0, 100.0, 105.0],
        "investing_cash_flow": [-36.0, -38.0, -40.0, -55.0],
        "financing_cash_flow": [-64.0, -72.0, -80.0, -75.0],
        "change_in_cash": [10.0, 10.0, 20.0, 30.0],
        "depreciation_amortisation": [16.0, 18.0, 20.0, 25.0],
        "dividends_paid": [55.6, 68.6, 63.0, 63.2],
    }
    for key, values in income.items():
        result["statements"]["income_statement"][key] = _line(LABELS.get(key, key), values)
    for key, values in balance.items():
        result["statements"]["balance_sheet"][key] = _line(LABELS.get(key, key), values)
    for key, values in cash.items():
        result["statements"]["cash_flow"][key] = _line(LABELS.get(key, key), values)
    result["notes"] = [
        "DEMONSTRATION DATASET. Northwind Industrial is fictional. These figures are not a company filing, a market price, or a vendor extract.",
        "The dataset is internally consistent so the integrated model, ratios and exports can be reviewed without an external data connection.",
    ]
    return result


def demo_profile() -> dict:
    retrieved = demo_statements()["retrieved_at"]
    return {
        "ticker": "DEMO",
        "name": "Northwind Industrial (Demonstration)",
        "logo_url": None,
        "sector": "Industrials",
        "industry": "Demonstration Machinery",
        "exchange": "DEMO",
        "country": "US",
        "currency": "USD",
        "market_cap": 1000.0,
        "share_price": 100.0,
        "previous_close": 98.0,
        "enterprise_value": 970.0,
        "shares_outstanding": 10.0,
        "beta": 1.1,
        "fiscal_year_end": "December",
        "website": None,
        "description": None,
        "company_type": "operating",
        "demonstration": True,
        "retrieved_at": retrieved,
        "source": "demonstration dataset",
        "provenance": {
            key: {
                "source": "demonstration dataset",
                "retrieved_at": retrieved,
                "currency": "USD" if key != "beta" and key != "shares_outstanding" else None,
                "kind": "demonstration",
            }
            for key in ("market_cap", "share_price", "enterprise_value", "shares_outstanding", "beta")
        },
    }


def demo_prices() -> dict:
    statements = demo_statements()
    dates = ["2024-01-31", "2024-06-28", "2024-12-31"]
    closes = [90.0, 96.0, 100.0]
    return {
        "ticker": "DEMO",
        "currency": "USD",
        "source": "demonstration dataset",
        "retrieved_at": statements["retrieved_at"],
        "dates": dates,
        "close": closes,
        "demonstration": True,
    }
