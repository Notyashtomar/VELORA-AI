"""Unit tests for the valuation engines and the demonstration company."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from app.engine.comps import analyse_comps
from app.engine.dcf import discount_cash_flows
from app.engine.formulas import FORMULAS
from app.engine.model import _build_checks, forecast_statements
from app.engine.ratios import compute_ratios
from app.engine.sensitivity import wacc_growth_matrix
from app.engine.wacc import calculate_wacc
from app.data.canonical import frames_to_statements


def _line(values):
    return {"label": "x", "source_field": "test", "kind": "reported", "values": values}


def one_year_statements() -> dict:
    return {
        "currency": "USD",
        "periods": [{"period_end": "2024-12-31", "fiscal_year": 2024, "fiscal_label": "FY2024", "ordinary_shares": 10, "diluted_shares": 10}],
        "statements": {
            "income_statement": {
                "revenue": _line([1000]),
                "cogs": _line([600]),
                "gross_profit": _line([400]),
                "ebitda": _line([200]),
                "depreciation_amortisation": _line([50]),
                "ebit": _line([150]),
                "interest_expense": _line([10]),
                "ebt": _line([140]),
                "tax_expense": _line([28]),
                "net_income": _line([112]),
                "eps": _line([11.2]),
            },
            "balance_sheet": {
                "cash": _line([100]),
                "accounts_receivable": _line([100]),
                "inventory": _line([50]),
                "current_assets": _line([250]),
                "net_ppe": _line([200]),
                "total_assets": _line([500]),
                "accounts_payable": _line([80]),
                "current_liabilities": _line([80]),
                "short_term_debt": _line([0]),
                "long_term_debt": _line([100]),
                "total_debt": _line([100]),
                "total_liabilities": _line([200]),
                "shareholders_equity": _line([300]),
                "ordinary_shares": _line([10]),
            },
            "cash_flow": {
                "operating_cash_flow": _line([150]),
                "capex": _line([40]),
                "free_cash_flow": _line([110]),
                "investing_cash_flow": _line([-40]),
                "financing_cash_flow": _line([-10]),
                "change_in_cash": _line([0]),
                "depreciation_amortisation": _line([50]),
                "dividends_paid": _line([0]),
            },
        },
    }


ASSUMPTIONS = {
    "horizon": 5,
    "revenue_growth": [0.10] * 5,
    "gross_margin": [0.40] * 5,
    "ebitda_margin": [0.20] * 5,
    "da_pct_sales": [0.05] * 5,
    "capex_pct_sales": [0.04] * 5,
    "tax_rate": [0.20] * 5,
    "dso": [36.5] * 5,
    "dio": [50 / 600 * 365] * 5,
    "dpo": [80 / 600 * 365] * 5,
    "payout": [0.0] * 5,
    "debt_repayment": [0.0] * 5,
    "new_debt": [0.0] * 5,
    "interest_rate": 0.10,
    "min_cash": 0.0,
    "share_count": 10,
}


def test_wacc_capm_weights():
    result = calculate_wacc(0.04, 1.2, 0.05, 0.06, 0.25, equity_value=800, debt_value=200)
    assert result["cost_of_equity"] == pytest.approx(0.04 + 1.2 * 0.05)
    assert result["cost_of_debt_after_tax"] == pytest.approx(0.06 * 0.75)
    assert result["wacc"] == pytest.approx(0.8 * 0.10 + 0.2 * 0.045)
    assert result["formulas"]["wacc"] == FORMULAS["wacc"]


def test_wacc_rejects_weights_that_do_not_sum_to_one():
    result = calculate_wacc(0.04, 1, 0.05, 0.06, 0.25, None, None, equity_weight=0.7, debt_weight=0.2)
    assert result["status"] == "blocked"


def test_dcf_gordon_hand_calculation():
    result = discount_cash_flows(
        fcff=[100, 110],
        wacc=0.10,
        terminal_method="gordon",
        terminal_growth=0.02,
        exit_multiple=None,
        exit_metric="ebitda",
        terminal_ebitda=None,
        terminal_ebit=None,
        net_debt=200,
        shares=10,
        current_price=100,
    )
    terminal = 110 * 1.02 / (0.10 - 0.02)
    pv_explicit = 100 / 1.1 + 110 / 1.21
    pv_terminal = terminal / 1.21
    enterprise = pv_explicit + pv_terminal
    assert result["status"] == "ok"
    assert result["terminal_value"] == pytest.approx(terminal)
    assert result["enterprise_value"] == pytest.approx(enterprise)
    assert result["equity_value"] == pytest.approx(enterprise - 200)
    assert result["implied_share_price"] == pytest.approx((enterprise - 200) / 10)
    assert result["upside"] == pytest.approx(result["implied_share_price"] / 100 - 1)


def test_gordon_is_blocked_when_growth_is_not_below_wacc():
    result = discount_cash_flows([100], 0.03, "gordon", 0.03, None, "ebitda", None, None, 0, 10, 10)
    assert result["status"] == "blocked"
    assert result["implied_share_price"] is None


def test_integrated_model_matches_hand_forecast_and_balances():
    result = forecast_statements(one_year_statements(), ASSUMPTIONS)
    assert result["status"] == "ok"
    assert result["forced_plug"] is False
    year = result["forecast"][0]
    assert year["revenue"] == pytest.approx(1100)
    assert year["ebit"] == pytest.approx(165)
    assert year["net_income"] == pytest.approx(124)
    assert year["ar"] == pytest.approx(110)
    assert year["inventory"] == pytest.approx(55)
    assert year["ap"] == pytest.approx(88)
    assert year["fcff"] == pytest.approx(136)
    assert year["cash"] == pytest.approx(228)
    assert year["balance_difference"] == pytest.approx(0, abs=1e-6)
    assert result["checks"]["balance_sheet"]["ok"]
    assert result["checks"]["cash_flow"]["ok"]
    assert result["checks"]["debt"]["ok"]
    assert result["checks"]["equity"]["ok"]


def test_revolver_is_explicit_and_balance_sheet_is_not_forced():
    assumptions = dict(ASSUMPTIONS)
    assumptions["min_cash"] = 1000
    result = forecast_statements(one_year_statements(), assumptions)
    year = result["forecast"][0]
    assert year["cash"] == pytest.approx(1000)
    assert year["revolver"] > 0
    assert year["balance_difference"] == pytest.approx(0, abs=1e-6)
    assert "revolver_draw" in year["debt_schedule"]
    broken = dict(year)
    broken["balance_difference"] = 50
    broken["total_assets"] = year["total_assets"] + 50
    checks = _build_checks([broken])
    assert checks["balance_sheet"]["ok"] is False


def test_missing_cash_blocks_the_model():
    statements = one_year_statements()
    statements["statements"]["balance_sheet"]["cash"] = _line([None])
    result = forecast_statements(statements, ASSUMPTIONS)
    assert result["status"] == "blocked"
    assert "cash" in result["missing"]
    assert result["forced_plug"] is False


def test_ratios_document_formulas_and_skip_divide_by_zero():
    ratios = compute_ratios(one_year_statements(), {"market_cap": 2000, "share_price": 200, "enterprise_value": 2000}, "operating")
    by_key = {item["key"]: item for item in ratios["ratios"]}
    assert by_key["gross_margin"]["latest"] == pytest.approx(0.4)
    assert by_key["gross_margin"]["formula"] == FORMULAS["gross_margin"]
    assert by_key["interest_coverage"]["latest"] == pytest.approx(15)
    statements = one_year_statements()
    statements["statements"]["income_statement"]["interest_expense"] = _line([0])
    zero = compute_ratios(statements, {"market_cap": 2000, "share_price": 200}, "operating")
    coverage = {item["key"]: item for item in zero["ratios"]}["interest_coverage"]
    assert coverage["latest"] is None
    assert "infinite" in coverage["series"][-1]["reason"]


def test_bank_ratios_are_marked_not_meaningful():
    ratios = compute_ratios(one_year_statements(), {"market_cap": 2000, "share_price": 200}, "bank")
    gross = next(item for item in ratios["ratios"] if item["key"] == "gross_margin")
    roe = next(item for item in ratios["ratios"] if item["key"] == "roe")
    assert gross["applicability"] == "not_meaningful"
    assert roe["applicability"] == "applicable"
    assert ratios["industry_benchmark"]["available"] is False


def test_comps_use_peer_median_and_exclude_banks_from_an_industrial_set():
    target = {"ticker": "TGT", "name": "Target Co", "sector": "Technology", "currency": "USD", "company_type": "operating", "market_cap": 1000, "enterprise_value": 1100, "revenue": 100, "ebitda": 20, "ebit": 15, "net_income": 10, "equity": 400, "cash": 50, "total_debt": 150}
    peers = [
        {"ticker": "P1", "sector": "Technology", "currency": "USD", "company_type": "operating", "market_cap": 500, "enterprise_value": 600, "revenue": 50, "ebitda": 10, "ebit": 8, "net_income": 5, "equity": 200, "cash": 20, "total_debt": 120},
        {"ticker": "P2", "sector": "Technology", "currency": "USD", "company_type": "operating", "market_cap": 900, "enterprise_value": 1000, "revenue": 100, "ebitda": 25, "ebit": 18, "net_income": 12, "equity": 300, "cash": 40, "total_debt": 140},
        {"ticker": "BANK", "sector": "Financial Services", "currency": "USD", "company_type": "bank", "market_cap": 100, "enterprise_value": 100, "revenue": 10, "ebitda": 1, "ebit": 1, "net_income": 1, "equity": 50, "cash": 10, "total_debt": 10},
    ]
    result = analyse_comps(target, peers)
    assert "BANK" in {item["ticker"] for item in result["excluded"]}
    ebitda_stat = result["statistics"]["ev_ebitda"]
    assert ebitda_stat["median"] == pytest.approx((60 + 40) / 2)
    implied = next(item for item in result["implied"] if item["method"] == "ev_ebitda")
    assert implied["enterprise_value"] == pytest.approx(50 * 20)
    assert implied["equity_value"] == pytest.approx(1000 - (150 - 50))
    assert not any("mixes currencies" in warning for warning in result["warnings"])


def test_mixed_currency_warning_and_no_absolute_average():
    target = {"ticker": "T", "sector": "Energy", "currency": "INR", "company_type": "operating", "market_cap": 10, "revenue": 5, "ebitda": 1, "ebit": 1, "net_income": 1, "equity": 4, "cash": 1, "total_debt": 1}
    peer = {"ticker": "U", "sector": "Energy", "currency": "USD", "company_type": "operating", "market_cap": 10, "revenue": 5, "ebitda": 1, "ebit": 1, "net_income": 1, "equity": 4, "cash": 1, "total_debt": 1}
    result = analyse_comps(target, [peer])
    assert any("mixes currencies" in warning for warning in result["warnings"])


def test_sensitivity_blocks_invalid_gordon_cells():
    matrix = wacc_growth_matrix([100, 110], net_debt=0, shares=10, current_price=50, wacc_axis=[0.08, 0.03], growth_axis=[0.02, 0.04])
    assert matrix["rows"][0]["cells"][0]["status"] == "ok"
    assert matrix["rows"][1]["cells"][1]["status"] == "blocked"
    assert matrix["rows"][1]["cells"][1]["share_price"] is None


def test_capex_sign_is_normalised_and_missing_values_stay_missing():
    income = pd.DataFrame({"2024-12-31": [100.0, None]}, index=["Total Revenue", "Net Income"])
    balance = pd.DataFrame({"2024-12-31": [10.0]}, index=["Cash And Cash Equivalents"])
    cash = pd.DataFrame({"2024-12-31": [-25.0]}, index=["Capital Expenditure"])
    statements = frames_to_statements(income, balance, cash, "AAPL", "test", "annual", "USD", 5, "standalone unavailable")
    capex = statements["statements"]["cash_flow"]["capex"]["values"]
    assert capex == [25.0]
    assert statements["statements"]["income_statement"]["net_income"]["values"] == [None]
    assert all(item is not None for item in statements["notes"])


def test_every_published_ratio_has_a_formula():
    ratios = compute_ratios(one_year_statements(), {"market_cap": 100, "share_price": 10}, "operating")
    for item in ratios["ratios"]:
        assert item["formula"]
        assert item["key"] in FORMULAS


def test_demo_company_valuation_balances_without_network():
    from app.config import get_settings
    from app.services.analysis import run_analysis

    result = run_analysis("DEMO", get_settings())
    assert result["demonstration"] is True
    assert result["model"]["checks"]["balance_sheet"]["ok"]
    assert result["model"]["checks"]["cash_flow"]["ok"]
    assert result["dcf"]["status"] == "ok"
    assert math.isfinite(result["dcf"]["implied_share_price"])
    assert result["wacc"]["wacc"] == pytest.approx(0.09072727272727273)
    assert {case["name"] for case in result["scenarios"]["cases"]} == {"bear", "base", "bull"}
    assert result["sensitivity"]["status"] == "ok"
    assert result["standalone"]["available"] is False
