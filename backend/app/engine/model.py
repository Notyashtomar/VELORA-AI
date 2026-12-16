"""Integrated three-statement forecast.

Cash is produced by the cash flow statement. A revolver is drawn or swept
only as an explicit financing line. The balance-sheet difference is reported.
It is never written down to zero.
"""

from __future__ import annotations

from typing import Any

from app.engine.mathutil import num

TOLERANCE_FLOOR = 1.0


def _line(statements: dict, statement: str, key: str, index: int) -> float | None:
    block = (statements.get("statements") or {}).get(statement, {}).get(key) or {}
    values = block.get("values") or []
    if index < 0 or index >= len(values):
        return None
    return num(values[index])


def prepare_base(statements: dict) -> dict[str, Any]:
    periods = statements.get("periods") or []
    if not periods:
        return {"ok": False, "missing": ["historical_periods"], "warnings": []}
    index = len(periods) - 1
    warnings: list[str] = []
    missing: list[str] = []

    revenue = _line(statements, "income_statement", "revenue", index)
    cogs = _line(statements, "income_statement", "cogs", index)
    gross_profit = _line(statements, "income_statement", "gross_profit", index)
    if cogs is None and revenue is not None and gross_profit is not None:
        cogs = revenue - gross_profit
    if gross_profit is None and revenue is not None and cogs is not None:
        gross_profit = revenue - cogs

    da = _line(statements, "income_statement", "depreciation_amortisation", index)
    if da is None:
        da = _line(statements, "cash_flow", "depreciation_amortisation", index)
    if da is not None and da < 0:
        da = abs(da)
        warnings.append("Depreciation was reported as a negative amount and is used as a positive non-cash charge.")

    ebit = _line(statements, "income_statement", "ebit", index)
    ebitda = _line(statements, "income_statement", "ebitda", index)
    if ebitda is None and ebit is not None and da is not None:
        ebitda = ebit + da
        warnings.append("EBITDA was derived as EBIT plus depreciation and amortisation.")
    if ebit is None and ebitda is not None and da is not None:
        ebit = ebitda - da
        warnings.append("EBIT was derived as EBITDA minus depreciation and amortisation.")

    interest = _line(statements, "income_statement", "interest_expense", index)
    if interest is not None and interest < 0:
        interest = abs(interest)
        warnings.append("Interest expense was reported as a negative amount and is used as a positive cost.")
    tax = _line(statements, "income_statement", "tax_expense", index)
    ebt = _line(statements, "income_statement", "ebt", index)
    net_income = _line(statements, "income_statement", "net_income", index)
    if ebt is None and ebit is not None and interest is not None:
        ebt = ebit - interest
    if net_income is None and ebt is not None and tax is not None:
        net_income = ebt - tax

    cash = _line(statements, "balance_sheet", "cash", index)
    ar = _line(statements, "balance_sheet", "accounts_receivable", index)
    inventory = _line(statements, "balance_sheet", "inventory", index)
    ppe = _line(statements, "balance_sheet", "net_ppe", index)
    total_assets = _line(statements, "balance_sheet", "total_assets", index)
    ap = _line(statements, "balance_sheet", "accounts_payable", index)
    short_debt = _line(statements, "balance_sheet", "short_term_debt", index)
    long_debt = _line(statements, "balance_sheet", "long_term_debt", index)
    total_debt = _line(statements, "balance_sheet", "total_debt", index)
    total_liabilities = _line(statements, "balance_sheet", "total_liabilities", index)
    equity = _line(statements, "balance_sheet", "shareholders_equity", index)

    if total_debt is None and (short_debt is not None or long_debt is not None):
        short_debt = short_debt or 0.0
        long_debt = long_debt or 0.0
        total_debt = short_debt + long_debt
    elif total_debt is not None and short_debt is None and long_debt is None:
        short_debt = 0.0
        long_debt = total_debt
        warnings.append(
            "Short-term and long-term debt were not reported separately. "
            "Reported total debt is classified as long-term for the schedule. This is a classification assumption, not a statement that current debt is zero."
        )
    elif total_debt is not None and short_debt is not None and long_debt is None:
        long_debt = total_debt - short_debt
    elif total_debt is not None and long_debt is not None and short_debt is None:
        short_debt = total_debt - long_debt
    elif (
        total_debt is not None
        and short_debt is not None
        and long_debt is not None
        and abs((short_debt + long_debt) - total_debt) > max(1.0, abs(total_debt) * 1e-6)
    ):
        warnings.append(
            "Short-term debt plus long-term debt did not equal reported total debt. "
            "The schedule keeps reported total debt, retains the short-term amount, and classifies the remainder as long-term."
        )
        long_debt = total_debt - short_debt

    if equity is None and total_assets is not None and total_liabilities is not None:
        equity = total_assets - total_liabilities
        warnings.append("Shareholders' equity was derived as total assets minus total liabilities.")
    if total_liabilities is None and total_assets is not None and equity is not None:
        total_liabilities = total_assets - equity
        warnings.append("Total liabilities were derived as total assets minus shareholders' equity.")

    for key, value in (
        ("revenue", revenue),
        ("total_assets", total_assets),
        ("cash", cash),
        ("total_debt", total_debt),
        ("shareholders_equity", equity),
        ("total_liabilities", total_liabilities),
    ):
        if value is None:
            missing.append(key)

    capex = _line(statements, "cash_flow", "capex", index)
    dividends = _line(statements, "cash_flow", "dividends_paid", index)
    if dividends is not None and dividends < 0:
        dividends = abs(dividends)

    period = periods[index]
    if missing:
        return {"ok": False, "missing": missing, "warnings": warnings, "period_end": period.get("period_end")}

    identified = {
        "accounts_receivable": ar is not None,
        "inventory": inventory is not None,
        "net_ppe": ppe is not None,
        "accounts_payable": ap is not None,
    }
    ar_v = ar if ar is not None else 0.0
    inv_v = inventory if inventory is not None else 0.0
    ppe_v = ppe if ppe is not None else 0.0
    ap_v = ap if ap is not None else 0.0
    identified_assets = cash + (ar_v if identified["accounts_receivable"] else 0.0) + (inv_v if identified["inventory"] else 0.0) + (ppe_v if identified["net_ppe"] else 0.0)
    residual_assets = total_assets - identified_assets
    identified_liab = (ap_v if identified["accounts_payable"] else 0.0) + (total_debt or 0.0)
    residual_liab = total_liabilities - identified_liab
    unclassified = total_assets - total_liabilities - equity
    tolerance = max(TOLERANCE_FLOOR, abs(total_assets) * 1e-9)
    if abs(unclassified) > max(tolerance, abs(total_assets) * 0.01):
        warnings.append(
            "Reported assets minus liabilities minus equity exceed 1% of assets. "
            "The gap is carried as a visible unclassified residual and held flat. It is not used to force later years to balance."
        )
    if not identified["accounts_receivable"]:
        warnings.append("Receivables were not separately reported. They stay inside residual assets, which are held flat. DSO is not applied.")
    if not identified["inventory"]:
        warnings.append("Inventory was not separately reported. It stays inside residual assets, which are held flat. DIO is not applied.")
    if not identified["accounts_payable"]:
        warnings.append("Payables were not separately reported. They stay inside residual liabilities, which are held flat. DPO is not applied.")
    if not identified["net_ppe"]:
        warnings.append(
            "Net PPE was not separately reported. Historical invested assets stay inside the residual and are held flat. "
            "Forecast capital expenditure and depreciation roll through a separate unallocated investment line."
        )

    return {
        "ok": True,
        "missing": [],
        "warnings": warnings,
        "period_end": period.get("period_end"),
        "fiscal_year": period.get("fiscal_year"),
        "fiscal_label": period.get("fiscal_label"),
        "currency": statements.get("currency"),
        "revenue": revenue,
        "cogs": cogs,
        "gross_profit": gross_profit,
        "ebitda": ebitda,
        "da": da if da is not None else 0.0,
        "da_reported": da is not None,
        "ebit": ebit,
        "interest_expense": interest,
        "ebt": ebt,
        "tax": tax,
        "net_income": net_income,
        "cash": cash,
        "ar": ar_v if identified["accounts_receivable"] else 0.0,
        "inventory": inv_v if identified["inventory"] else 0.0,
        "ppe": ppe_v if identified["net_ppe"] else 0.0,
        "unallocated_investment": 0.0,
        "residual_assets": residual_assets,
        "ap": ap_v if identified["accounts_payable"] else 0.0,
        "short_term_debt": short_debt or 0.0,
        "long_term_debt": long_debt or 0.0,
        "debt": total_debt or 0.0,
        "revolver": 0.0,
        "residual_liabilities": residual_liab,
        "equity": equity,
        "unclassified": unclassified,
        "capex": capex,
        "dividends": dividends,
        "identified": identified,
        "phase": "historical",
    }


def _pick(values: list | None, index: int) -> float | None:
    if not values or index >= len(values):
        return None
    return num(values[index])


def forecast_statements(statements: dict, assumptions: dict) -> dict[str, Any]:
    base = prepare_base(statements)
    if not base["ok"]:
        return {
            "status": "blocked",
            "missing": base["missing"],
            "warnings": base["warnings"],
            "years": [],
            "checks": _empty_checks(),
            "forced_plug": False,
        }

    horizon = int(assumptions.get("horizon") or 5)
    warnings = list(base["warnings"])
    missing: list[str] = []
    if base["revenue"] <= 0:
        missing.append("revenue")
        warnings.append("Latest reported revenue is not positive, so a growth forecast cannot be anchored.")

    growth = assumptions.get("revenue_growth") or []
    ebitda_margins = assumptions.get("ebitda_margin") or []
    gross_margins = assumptions.get("gross_margin") or []
    da_pcts = assumptions.get("da_pct_sales") or []
    capex_pcts = assumptions.get("capex_pct_sales") or []
    tax_rates = assumptions.get("tax_rate") or []
    dsos = assumptions.get("dso") or []
    dios = assumptions.get("dio") or []
    dpos = assumptions.get("dpo") or []
    payouts = assumptions.get("payout") or []
    repayments = assumptions.get("debt_repayment") or []
    issues = assumptions.get("new_debt") or []
    interest_rate = num(assumptions.get("interest_rate"))
    min_cash = num(assumptions.get("min_cash"))
    if min_cash is None:
        min_cash = 0.0
    share_count = num(assumptions.get("share_count"))

    if interest_rate is None:
        opening_interest_base = base["debt"] + base["revolver"]
        if opening_interest_base > 0 and base["interest_expense"] is not None:
            interest_rate = base["interest_expense"] / opening_interest_base
            warnings.append("Interest rate was implied from the latest interest expense divided by opening debt. Interest is charged on the opening balance.")
        elif opening_interest_base == 0:
            interest_rate = 0.0
            warnings.append("No opening debt is outstanding. The interest rate is held at zero until debt is issued; this is an assumption.")
        else:
            missing.append("interest_rate")

    prev = base
    years = [_historical_year(base)]
    forecast_years = []

    for index in range(horizon):
        rate_g = _pick(growth, index)
        if rate_g is None:
            missing.append(f"revenue_growth[{index}]")
            break
        revenue = prev["revenue"] * (1 + rate_g)

        gross_margin = _pick(gross_margins, index)
        if gross_margin is None and prev["gross_profit"] is not None and prev["revenue"]:
            gross_margin = prev["gross_profit"] / prev["revenue"]
        ebitda_margin = _pick(ebitda_margins, index)
        if ebitda_margin is None and prev["ebitda"] is not None and prev["revenue"]:
            ebitda_margin = prev["ebitda"] / prev["revenue"]
        if gross_margin is None:
            missing.append("gross_margin")
        if ebitda_margin is None:
            missing.append("ebitda_margin")
        if gross_margin is None or ebitda_margin is None:
            break

        gross_profit = revenue * gross_margin
        cogs = revenue - gross_profit
        ebitda = revenue * ebitda_margin
        opex = gross_profit - ebitda
        if opex < 0:
            warnings.append(f"Forecast year {index + 1}: EBITDA margin is above gross margin, so operating expenses excluding D&A are negative. The figures were not clamped.")

        da_pct = _pick(da_pcts, index)
        if da_pct is None and prev["revenue"] and prev["da"] is not None and base["da_reported"]:
            da_pct = prev["da"] / prev["revenue"] if prev.get("phase") == "historical" else None
        if da_pct is None and base["da_reported"] and base["revenue"]:
            da_pct = base["da"] / base["revenue"]
        if da_pct is None:
            if base["da_reported"]:
                da = prev["da"]
                da_method = "held_flat"
                warnings.append(f"Forecast year {index + 1}: D&A percent of sales was unavailable, so D&A was held at the prior amount.")
            else:
                missing.append("da_pct_sales")
                break
        else:
            da = revenue * da_pct
            da_method = "percent_of_sales"
        ebit = ebitda - da

        opening_debt_for_interest = prev["debt"] + prev["revolver"]
        interest = opening_debt_for_interest * (interest_rate or 0.0)
        ebt = ebit - interest
        tax_rate = _pick(tax_rates, index)
        if tax_rate is None and prev.get("ebt") not in (None, 0) and prev.get("tax") is not None and prev["ebt"] > 0:
            tax_rate = prev["tax"] / prev["ebt"]
        if tax_rate is None and base["ebt"] and base["tax"] is not None and base["ebt"] > 0:
            tax_rate = base["tax"] / base["ebt"]
        if tax_rate is None:
            missing.append("tax_rate")
            break
        tax = ebt * tax_rate if ebt > 0 else 0.0
        net_income = ebt - tax

        ar, ar_method = _working_capital_balance(
            identified=base["identified"]["accounts_receivable"],
            days=_pick(dsos, index),
            flow=revenue,
            previous=prev["ar"],
            label="DSO",
        )
        inventory, inv_method = _working_capital_balance(
            identified=base["identified"]["inventory"],
            days=_pick(dios, index),
            flow=cogs if cogs > 0 else None,
            previous=prev["inventory"],
            label="DIO",
        )
        ap, ap_method = _working_capital_balance(
            identified=base["identified"]["accounts_payable"],
            days=_pick(dpos, index),
            flow=cogs if cogs > 0 else None,
            previous=prev["ap"],
            label="DPO",
        )

        capex_pct = _pick(capex_pcts, index)
        if capex_pct is None and base["capex"] is not None and base["revenue"]:
            capex_pct = base["capex"] / base["revenue"]
        if capex_pct is None:
            missing.append("capex_pct_sales")
            break
        capex = revenue * capex_pct

        if base["identified"]["net_ppe"]:
            ppe = prev["ppe"] + capex - da
            unallocated = 0.0
            ppe_method = "rollforward"
        else:
            ppe = 0.0
            unallocated = prev["unallocated_investment"] + capex - da
            ppe_method = "unallocated_rollforward"
        if ppe < 0 or unallocated < 0:
            warnings.append(f"Forecast year {index + 1}: depreciation exceeds net invested capital. The balance was not floored at zero.")

        requested_repay = _pick(repayments, index) or 0.0
        new_debt = _pick(issues, index) or 0.0
        if requested_repay < 0 or new_debt < 0:
            missing.append("debt_schedule")
            warnings.append("Debt issuance and repayment must be zero or positive.")
            break
        applied_repay = min(requested_repay, prev["short_term_debt"] + prev["long_term_debt"])
        if applied_repay + 1e-6 < requested_repay:
            warnings.append(f"Forecast year {index + 1}: scheduled repayment was limited to the opening funded debt balance.")
        long_debt = prev["long_term_debt"]
        short_debt = prev["short_term_debt"]
        long_pay = min(long_debt, applied_repay)
        long_debt -= long_pay
        short_pay = applied_repay - long_pay
        short_debt -= short_pay
        long_debt += new_debt
        debt = short_debt + long_debt

        payout = _pick(payouts, index)
        if payout is None:
            payout = 0.0
        dividends = max(net_income, 0.0) * payout
        equity = prev["equity"] + net_income - dividends
        residual_assets = prev["residual_assets"]
        residual_liab = prev["residual_liabilities"]
        unclassified = prev["unclassified"]

        delta_ar = ar - prev["ar"]
        delta_inv = inventory - prev["inventory"]
        delta_ap = ap - prev["ap"]
        delta_residual_assets = residual_assets - prev["residual_assets"]
        delta_residual_liab = residual_liab - prev["residual_liabilities"]
        cfo = net_income + da - delta_ar - delta_inv + delta_ap - delta_residual_assets + delta_residual_liab
        cfi = -capex
        cff = (debt - prev["debt"]) - dividends
        cash = prev["cash"] + cfo + cfi + cff

        revolver = prev["revolver"]
        revolver_draw = 0.0
        revolver_sweep = 0.0
        if cash < min_cash:
            revolver_draw = min_cash - cash
            revolver += revolver_draw
            cash = min_cash
            cff += revolver_draw
        elif revolver > 0 and cash > min_cash:
            revolver_sweep = min(revolver, cash - min_cash)
            revolver -= revolver_sweep
            cash -= revolver_sweep
            cff -= revolver_sweep

        assets = cash + ar + inventory + ppe + unallocated + residual_assets
        liabilities = ap + debt + revolver + residual_liab
        liabilities_and_equity = liabilities + equity + unclassified
        balance_difference = assets - liabilities_and_equity
        cash_change_bs = cash - prev["cash"]
        cash_change_cfs = cfo + cfi + cff

        prior_nwc = prev["ar"] + prev["inventory"] - prev["ap"]
        nwc = ar + inventory - ap
        delta_nwc = nwc - prior_nwc
        nopat = ebit * (1 - tax_rate)
        fcff = nopat + da - capex - delta_nwc
        fiscal_year = (base.get("fiscal_year") or 0) + index + 1

        year = {
            "phase": "forecast",
            "year_index": index + 1,
            "fiscal_year": fiscal_year if base.get("fiscal_year") else None,
            "fiscal_label": f"FY{fiscal_year}E" if base.get("fiscal_year") else f"Year {index + 1}E",
            "revenue": revenue,
            "cogs": cogs,
            "gross_profit": gross_profit,
            "operating_expenses": opex,
            "ebitda": ebitda,
            "da": da,
            "ebit": ebit,
            "interest_expense": interest,
            "ebt": ebt,
            "tax": tax,
            "net_income": net_income,
            "eps": None if not share_count else net_income / share_count,
            "cash": cash,
            "ar": ar,
            "inventory": inventory,
            "ppe": ppe,
            "unallocated_investment": unallocated,
            "residual_assets": residual_assets,
            "total_assets": assets,
            "ap": ap,
            "short_term_debt": short_debt,
            "long_term_debt": long_debt,
            "debt": debt,
            "revolver": revolver,
            "residual_liabilities": residual_liab,
            "total_liabilities": liabilities,
            "equity": equity,
            "unclassified": unclassified,
            "liabilities_and_equity": liabilities_and_equity,
            "capex": capex,
            "dividends": dividends,
            "cfo": cfo,
            "cfi": cfi,
            "cff": cff,
            "net_change_in_cash": cash_change_cfs,
            "opening_cash": prev["cash"],
            "nwc": nwc,
            "delta_nwc": delta_nwc,
            "nopat": nopat,
            "fcff": fcff,
            "balance_difference": balance_difference,
            "methods": {
                "depreciation": da_method,
                "receivables": ar_method,
                "inventory": inv_method,
                "payables": ap_method,
                "ppe": ppe_method,
                "interest": "opening_balance",
                "tax_loss": "no_tax_credit",
                "shares": "held_constant" if share_count else "unavailable",
            },
            "debt_schedule": {
                "opening_funded_debt": prev["debt"],
                "issuance": new_debt,
                "repayment_requested": requested_repay,
                "repayment_applied": applied_repay,
                "ending_funded_debt": debt,
                "opening_revolver": prev["revolver"],
                "revolver_draw": revolver_draw,
                "revolver_sweep": revolver_sweep,
                "ending_revolver": revolver,
                "interest": interest,
                "interest_base": opening_debt_for_interest,
            },
            "equity_rollforward": {
                "opening": prev["equity"],
                "net_income": net_income,
                "dividends": dividends,
                "expected_closing": prev["equity"] + net_income - dividends,
                "closing": equity,
            },
            "cash_reconciliation": {
                "opening": prev["cash"],
                "cfo": cfo,
                "cfi": cfi,
                "cff": cff,
                "change_from_statement": cash_change_cfs,
                "change_on_balance_sheet": cash_change_bs,
                "difference": cash_change_cfs - cash_change_bs,
            },
            "drivers": {
                "revenue_growth": rate_g,
                "gross_margin": gross_margin,
                "ebitda_margin": ebitda_margin,
                "da_pct_sales": da_pct,
                "capex_pct_sales": capex_pct,
                "tax_rate": tax_rate,
                "interest_rate": interest_rate,
                "payout": payout,
            },
            "trace": {
                "fcff": {
                    "formula": "EBIT × (1 − tax rate) + D&A − capex − change in NWC",
                    "ebit": ebit,
                    "tax_rate": tax_rate,
                    "nopat": nopat,
                    "da": da,
                    "capex": capex,
                    "delta_nwc": delta_nwc,
                    "value": fcff,
                    "nwc_definition": "Accounts receivable + inventory − accounts payable. Residual assets and liabilities are excluded and, unless edited, are held flat.",
                }
            },
        }
        forecast_years.append(year)
        years.append(year)
        prev = year

    if missing:
        return {
            "status": "blocked",
            "missing": list(dict.fromkeys(missing)),
            "warnings": warnings,
            "base": _public_base(base),
            "years": years,
            "checks": _empty_checks(),
            "forced_plug": False,
            "interest_rate_used": interest_rate,
        }

    checks = _build_checks(forecast_years)
    return {
        "status": "ok",
        "missing": [],
        "warnings": warnings,
        "base": _public_base(base),
        "years": years,
        "forecast": forecast_years,
        "checks": checks,
        "forced_plug": False,
        "plug_policy": (
            "Cash equals opening cash plus the cash flow statement. "
            "The revolver funds only a shortfall below the minimum-cash assumption and is disclosed on the debt schedule. "
            "Residual and unclassified balances are held flat and remain visible. "
            "No balancing figure is forced through equity or through an unnamed plug."
        ),
        "interest_convention": "Interest is charged on opening funded debt plus the opening revolver. Draws during the year do not accrue in that year.",
        "interest_rate_used": interest_rate,
        "share_count": share_count,
        "definitions": {
            "nwc": "Accounts receivable + inventory − accounts payable",
            "fcff": "EBIT × (1 − tax rate) + depreciation and amortisation − capital expenditure − change in net working capital",
            "tax": "Tax is the tax-rate assumption multiplied by profit before tax when that profit is positive. Losses do not create a tax credit in this build.",
        },
    }


def _working_capital_balance(identified: bool, days: float | None, flow: float | None, previous: float, label: str) -> tuple[float, str]:
    if not identified:
        return previous, "not_separately_reported"
    if days is None or flow is None:
        return previous, "held_flat"
    return flow * days / 365.0, label.lower()


def _historical_year(base: dict) -> dict[str, Any]:
    assets = base["cash"] + base["ar"] + base["inventory"] + base["ppe"] + base["unallocated_investment"] + base["residual_assets"]
    liabilities = base["ap"] + base["debt"] + base["revolver"] + base["residual_liabilities"]
    liabilities_and_equity = liabilities + base["equity"] + base["unclassified"]
    return {
        "phase": "historical",
        "year_index": 0,
        "fiscal_year": base.get("fiscal_year"),
        "fiscal_label": base.get("fiscal_label"),
        "period_end": base.get("period_end"),
        "revenue": base["revenue"],
        "cogs": base["cogs"],
        "gross_profit": base["gross_profit"],
        "ebitda": base["ebitda"],
        "da": base["da"],
        "ebit": base["ebit"],
        "interest_expense": base["interest_expense"],
        "ebt": base["ebt"],
        "tax": base["tax"],
        "net_income": base["net_income"],
        "cash": base["cash"],
        "ar": base["ar"],
        "inventory": base["inventory"],
        "ppe": base["ppe"],
        "unallocated_investment": 0.0,
        "residual_assets": base["residual_assets"],
        "total_assets": assets,
        "ap": base["ap"],
        "short_term_debt": base["short_term_debt"],
        "long_term_debt": base["long_term_debt"],
        "debt": base["debt"],
        "revolver": 0.0,
        "residual_liabilities": base["residual_liabilities"],
        "total_liabilities": liabilities,
        "equity": base["equity"],
        "unclassified": base["unclassified"],
        "liabilities_and_equity": liabilities_and_equity,
        "balance_difference": assets - liabilities_and_equity,
        "capex": base["capex"],
        "dividends": base["dividends"],
        "nwc": base["ar"] + base["inventory"] - base["ap"],
    }


def _public_base(base: dict) -> dict[str, Any]:
    hidden = {"ok", "missing"}
    return {key: value for key, value in base.items() if key not in hidden}


def _empty_checks() -> dict[str, Any]:
    return {
        "balance_sheet": {"ok": False, "years": []},
        "cash_flow": {"ok": False, "years": []},
        "debt": {"ok": False, "years": []},
        "equity": {"ok": False, "years": []},
    }


def _build_checks(years: list[dict]) -> dict[str, Any]:
    balance_rows = []
    cash_rows = []
    debt_rows = []
    equity_rows = []
    for year in years:
        tolerance = max(TOLERANCE_FLOOR, abs(year["total_assets"]) * 1e-8)
        balance_rows.append(
            {
                "fiscal_label": year["fiscal_label"],
                "assets": year["total_assets"],
                "liabilities_and_equity": year["liabilities_and_equity"],
                "difference": year["balance_difference"],
                "tolerance": tolerance,
                "ok": abs(year["balance_difference"]) <= tolerance,
            }
        )
        cash = year["cash_reconciliation"]
        cash_rows.append(
            {
                "fiscal_label": year["fiscal_label"],
                **cash,
                "ok": abs(cash["difference"]) <= tolerance,
            }
        )
        schedule = year["debt_schedule"]
        funded_expected = schedule["opening_funded_debt"] + schedule["issuance"] - schedule["repayment_applied"]
        revolver_expected = schedule["opening_revolver"] + schedule["revolver_draw"] - schedule["revolver_sweep"]
        debt_rows.append(
            {
                "fiscal_label": year["fiscal_label"],
                "funded_expected": funded_expected,
                "funded_actual": schedule["ending_funded_debt"],
                "revolver_expected": revolver_expected,
                "revolver_actual": schedule["ending_revolver"],
                "ok": abs(funded_expected - schedule["ending_funded_debt"]) <= tolerance and abs(revolver_expected - schedule["ending_revolver"]) <= tolerance,
            }
        )
        roll = year["equity_rollforward"]
        equity_rows.append(
            {
                "fiscal_label": year["fiscal_label"],
                **roll,
                "difference": roll["closing"] - roll["expected_closing"],
                "ok": abs(roll["closing"] - roll["expected_closing"]) <= tolerance,
                "limitation": "The rollforward is net income minus dividends. Other comprehensive income, share issuance and buybacks are not in the feed and are not modeled.",
            }
        )
    return {
        "balance_sheet": {"ok": all(row["ok"] for row in balance_rows), "years": balance_rows},
        "cash_flow": {"ok": all(row["ok"] for row in cash_rows), "years": cash_rows},
        "debt": {"ok": all(row["ok"] for row in debt_rows), "years": debt_rows},
        "equity": {"ok": all(row["ok"] for row in equity_rows), "years": equity_rows},
    }
