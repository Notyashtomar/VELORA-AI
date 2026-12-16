"""Orchestrate retrieval and the valuation engines.

Historical figures are loaded by the data service. This module does not invent
missing market data. Assumptions are labeled separately from reported inputs.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from app.data.errors import DataUnavailable
from app.data.fx import spot_quote, translate_profile, translate_statements
from app.engine.assumptions import apply_forecast_method, derive_assumptions, merge_assumptions
from app.engine.comps import analyse_comps
from app.engine.dcf import discount_cash_flows
from app.engine.model import forecast_statements
from app.engine.quality import assess_quality
from app.engine.ratios import compute_ratios
from app.engine.scenarios import resolve_presets, run_scenarios
from app.engine.sensitivity import driver_matrix, exit_multiple_matrix, margins_around, wacc_growth_matrix
from app.engine.wacc import calculate_wacc
from app.services.market import MarketDataService

LIST_KEYS = (
    "revenue_growth",
    "gross_margin",
    "ebitda_margin",
    "da_pct_sales",
    "capex_pct_sales",
    "tax_rate",
    "dso",
    "dio",
    "dpo",
    "payout",
    "debt_repayment",
    "new_debt",
)
MONEY_PROFILE_KEYS = ("market_cap", "share_price", "previous_close", "enterprise_value")


def run_analysis(
    ticker: str,
    settings,
    session=None,
    assumptions_override: dict | None = None,
    include_comps: bool = False,
    peers: list[str] | None = None,
    period_type: str = "annual",
    display_currency: str | None = None,
    refresh: bool = False,
) -> dict:
    if period_type not in {"annual", "quarterly"}:
        period_type = "annual"
    market = MarketDataService(settings, session)
    try:
        loaded = market.load(ticker, period_type=period_type, refresh=refresh)
    except DataUnavailable as exc:
        return {
            "status": "unavailable",
            "ticker": ticker.upper(),
            "reason": exc.message,
            "provider": exc.provider,
        }

    profile = loaded["profile"]
    statements = loaded["statements"]
    prices = loaded["prices"]
    native_currency = statements.get("currency") or profile.get("currency")
    fx = None
    fx_warning = None
    if display_currency and native_currency and display_currency.upper() != native_currency.upper():
        if profile.get("demonstration"):
            fx_warning = "The demonstration dataset is denominated in USD and is not translated."
        else:
            fx = spot_quote(native_currency, display_currency)
            if fx is None:
                fx_warning = f"No spot rate was retrieved for {native_currency} to {display_currency.upper()}. Figures remain in {native_currency}."
            else:
                statements = translate_statements(statements, fx)
                profile = translate_profile(profile, fx)

    company_type = profile.get("company_type") or "operating"
    quality = assess_quality(statements, profile, company_type)
    prices_by_period = _prices_for_periods(prices, statements.get("periods") or [])
    ratios = compute_ratios(statements, profile, company_type, prices_by_period)

    risk_free = loaded.get("risk_free") or {}
    derived = derive_assumptions(
        statements,
        {
            "risk_free_rate": risk_free.get("rate"),
            "risk_free_provenance": risk_free.get("provenance") or ("market_data" if risk_free.get("rate") is not None else "required"),
            "beta": profile.get("beta"),
            "beta_provenance": "demonstration" if profile.get("demonstration") else ("market_data" if profile.get("beta") is not None else "required"),
            "shares_outstanding": _share_count(statements, profile),
            "peer_suggestions": loaded.get("peer_suggestions") or [],
        },
    )
    assumptions = merge_assumptions(derived["assumptions"], assumptions_override)
    assumptions = _cap_horizon(assumptions)
    if not assumptions_override or assumptions_override.get("forecast_method"):
        assumptions = apply_forecast_method(assumptions, derived["statistics"])
    provenance = dict(derived["provenance"])
    if assumptions_override:
        for key in assumptions_override:
            if key != "scenarios":
                provenance[key] = "user"

    model = forecast_statements(statements, assumptions) if period_type == "annual" else _quarterly_model_block()
    warnings = list(derived["warnings"]) + list(model.get("warnings") or [])
    if company_type == "bank":
        warnings.append(
            "Sector and industry classify this company as a bank. An industrial three-statement model and unlevered FCFF discount are not the standard primary valuation for a deposit-taking bank. "
            "Results below are a mechanical calculation on the mapped lines, not a residual-income or dividend-discount valuation."
        )
    if company_type == "financial":
        warnings.append("This company is classified as a financial institution. Industrial margins, turnover and unlevered DCF need to be read with that limitation.")
    if fx_warning:
        warnings.append(fx_warning)
    if not loaded["segments"].get("available"):
        warnings.append(loaded["segments"].get("reason") or "Segment revenue is unavailable, so a segment forecast cannot be built.")
    if risk_free.get("interpretation"):
        warnings.append(risk_free["interpretation"])
    elif risk_free.get("rate") is None and not profile.get("demonstration"):
        warnings.append("No government yield was retrieved for this listing's currency area. Enter a risk-free rate before WACC can be calculated. The US 10-year yield is not used for Indian listings.")

    net_debt = _net_debt(model)
    shares = assumptions.get("share_count")
    price = profile.get("share_price")
    wacc = _wacc(assumptions, profile, model, provenance, risk_free)
    dcf = _dcf(model, assumptions, wacc, net_debt, shares, price)

    def runner(case_assumptions: dict) -> dict:
        case_model = forecast_statements(statements, case_assumptions)
        case_wacc_value = _scenario_wacc(wacc, case_assumptions)
        case_net_debt = _net_debt(case_model)
        case_wacc = {"status": "ok", "wacc": case_wacc_value, "notes": [], "missing": []} if case_wacc_value is not None else wacc
        case_dcf = _dcf(case_model, case_assumptions, case_wacc, case_net_debt, case_assumptions.get("share_count"), price)
        status = "ok" if case_model.get("status") == "ok" and case_dcf.get("status") == "ok" else "blocked"
        return {"status": status, "missing": case_model.get("missing") or [], "model": case_model, "dcf": case_dcf, "wacc": case_wacc_value}

    if period_type == "annual":
        scenarios = run_scenarios(assumptions, resolve_presets((assumptions.get("scenarios") or {})), runner)
        scenarios["cases"] = [_compact_case(case) for case in scenarios["cases"]]
        sensitivity = _sensitivity(model, assumptions, dcf, wacc, net_debt, shares, price, runner)
    else:
        scenarios = {"cases": [], "note": "Bull, base and bear cases use the annual integrated model. Quarterly statements are for historical review."}
        sensitivity = {"status": "blocked", "reason": "Sensitivity uses the annual forecast.", "matrices": {}}

    comps = None
    if include_comps:
        selected = _clean_peers(peers or assumptions.get("peers") or [])
        comps = _comps(market, ticker, profile, statements, selected, refresh)

    return {
        "status": "ok",
        "ticker": profile.get("ticker") or ticker.upper(),
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "currency": statements.get("currency"),
        "native_currency": native_currency,
        "fx": fx,
        "period_type": period_type,
        "basis": statements.get("basis"),
        "standalone": {"available": False, "reason": statements.get("standalone_reason")},
        "company_type": company_type,
        "demonstration": bool(profile.get("demonstration") or statements.get("demonstration")),
        "profile": profile,
        "price_history": prices,
        "statements": statements,
        "quality": quality,
        "ratios": ratios,
        "assumptions": assumptions,
        "assumption_provenance": provenance,
        "assumption_statistics": derived["statistics"],
        "model": _public_model(model),
        "wacc": wacc,
        "dcf": dcf,
        "scenarios": scenarios,
        "sensitivity": sensitivity,
        "comps": comps,
        "segments": loaded["segments"],
        "filings": loaded["filings"],
        "peer_suggestions": loaded.get("peer_suggestions") or [],
        "warnings": _unique(warnings),
        "sources": _sources(profile, statements, prices, risk_free, fx, loaded["filings"]),
        "disclaimer": "VALORA AI is an analytical tool. It is not investment advice, a solicitation, or a recommendation to buy or sell any security.",
    }


def _quarterly_model_block() -> dict:
    return {
        "status": "blocked",
        "missing": ["annual_statements"],
        "warnings": ["The integrated forecast uses annual fiscal periods. Switch the period back to annual to run the model."],
        "years": [],
        "checks": {},
        "forced_plug": False,
    }


def _cap_horizon(assumptions: dict) -> dict:
    capped = dict(assumptions)
    capped["horizon"] = 5
    for key in LIST_KEYS:
        value = capped.get(key)
        if isinstance(value, list):
            capped[key] = (value + [value[-1]] * 5)[:5] if value else [None] * 5
    return capped


def _share_count(statements: dict, profile: dict):
    periods = statements.get("periods") or []
    if periods:
        latest = periods[-1]
        if latest.get("diluted_shares"):
            return latest["diluted_shares"]
        if latest.get("ordinary_shares"):
            return latest["ordinary_shares"]
    return profile.get("shares_outstanding")


def _prices_for_periods(prices: dict, periods: list[dict]) -> dict[str, float]:
    dated = list(zip(prices.get("dates") or [], prices.get("close") or []))
    mapped = {}
    for period in periods:
        end = period.get("period_end")
        if not end:
            continue
        try:
            end_date = date.fromisoformat(end[:10])
        except ValueError:
            continue
        best = None
        best_gap = 10_000
        for stamp, close in dated:
            try:
                stamp_date = date.fromisoformat(str(stamp)[:10])
            except ValueError:
                continue
            gap = abs((stamp_date - end_date).days)
            if gap < best_gap:
                best = close
                best_gap = gap
        if best is not None and best_gap <= 45:
            mapped[end] = float(best)
    return mapped


def _wacc(assumptions: dict, profile: dict, model: dict, provenance: dict, risk_free: dict) -> dict:
    base = model.get("base") or {}
    debt_value = base.get("debt")
    return calculate_wacc(
        risk_free_rate=assumptions.get("risk_free_rate"),
        beta=assumptions.get("beta"),
        equity_risk_premium=assumptions.get("equity_risk_premium"),
        cost_of_debt=assumptions.get("cost_of_debt") if assumptions.get("cost_of_debt") is not None else assumptions.get("interest_rate"),
        tax_rate=assumptions.get("wacc_tax_rate") if assumptions.get("wacc_tax_rate") is not None else _first(assumptions.get("tax_rate")),
        equity_value=profile.get("market_cap"),
        debt_value=debt_value,
        equity_weight=assumptions.get("equity_weight"),
        debt_weight=assumptions.get("debt_weight"),
        wacc_override=assumptions.get("wacc_override"),
        provenance={
            "risk_free_rate": provenance.get("risk_free_rate"),
            "beta": provenance.get("beta"),
            "equity_risk_premium": provenance.get("equity_risk_premium"),
            "cost_of_debt": provenance.get("cost_of_debt") or provenance.get("interest_rate"),
            "tax_rate": provenance.get("tax_rate"),
            "risk_free_detail": {key: risk_free.get(key) for key in ("source", "raw", "symbol", "interpretation", "retrieved_at") if risk_free},
        },
    )


def _dcf(model: dict, assumptions: dict, wacc: dict, net_debt, shares, price) -> dict:
    if model.get("status") != "ok":
        return {"status": "blocked", "reason": "The forecast is blocked, so unlevered free cash flow is not available.", "missing": model.get("missing") or [], "years": [], "bridge": []}
    forecast = model.get("forecast") or []
    fcff = [year.get("fcff") for year in forecast]
    ebitda = [year.get("ebitda") for year in forecast]
    rate = wacc.get("wacc") if wacc.get("status") == "ok" else None
    if rate is None:
        return {"status": "blocked", "reason": "WACC is unavailable. " + " ".join(wacc.get("notes") or []), "missing": wacc.get("missing") or [], "years": [], "bridge": []}
    result = discount_cash_flows(
        fcff=fcff,
        wacc=rate,
        terminal_method=assumptions.get("terminal_method") or "gordon",
        terminal_growth=assumptions.get("terminal_growth"),
        exit_multiple=assumptions.get("exit_multiple"),
        exit_metric=assumptions.get("exit_metric") or "ebitda",
        terminal_ebitda=ebitda[-1] if ebitda else None,
        terminal_ebit=forecast[-1].get("ebit") if forecast else None,
        net_debt=net_debt,
        shares=shares,
        current_price=price,
        mid_year=bool(assumptions.get("mid_year")),
        ebitda_path=ebitda,
    )
    result["net_debt_basis"] = "Latest reported book debt minus latest reported cash. Forecast ending cash is not used in the bridge."
    result["share_basis"] = "Diluted average shares when reported, otherwise ordinary shares or the vendor share count. The count is held constant."
    return result


def _scenario_wacc(base_wacc: dict, case_assumptions: dict):
    override = case_assumptions.get("wacc_override")
    delta = case_assumptions.get("wacc_delta") or 0.0
    if override is not None:
        return override + delta
    if base_wacc.get("wacc") is None:
        return None
    return base_wacc["wacc"] + delta


def _net_debt(model: dict):
    base = model.get("base") or {}
    if base.get("debt") is None or base.get("cash") is None:
        return None
    return base["debt"] + (base.get("revolver") or 0) - base["cash"]


def _compact_case(case: dict) -> dict:
    result = case.get("result") or {}
    model = result.get("model") or {}
    forecast = model.get("forecast") or []
    dcf = result.get("dcf") or {}
    return {
        "name": case["name"],
        "label": case["label"],
        "preset": case["preset"],
        "assumptions_used": case["assumptions_used"],
        "provenance": "scenario_assumption",
        "status": result.get("status"),
        "missing": result.get("missing") or [],
        "wacc": result.get("wacc"),
        "revenue": [year.get("revenue") for year in forecast],
        "ebitda": [year.get("ebitda") for year in forecast],
        "net_income": [year.get("net_income") for year in forecast],
        "fcff": [year.get("fcff") for year in forecast],
        "checks": {
            "balance_sheet": (model.get("checks") or {}).get("balance_sheet", {}).get("ok"),
            "cash_flow": (model.get("checks") or {}).get("cash_flow", {}).get("ok"),
        },
        "dcf": {
            "status": dcf.get("status"),
            "reason": dcf.get("reason"),
            "enterprise_value": dcf.get("enterprise_value"),
            "equity_value": dcf.get("equity_value"),
            "implied_share_price": dcf.get("implied_share_price"),
            "upside": dcf.get("upside"),
            "terminal_value": dcf.get("terminal_value"),
        },
    }


def _sensitivity(model, assumptions, dcf, wacc, net_debt, shares, price, runner) -> dict:
    if model.get("status") != "ok" or dcf.get("status") != "ok":
        return {
            "status": "blocked",
            "reason": "Sensitivity runs after a successful base-case forecast and DCF. Fix the blocked inputs first.",
            "matrices": {},
        }
    forecast = model.get("forecast") or []
    fcff = [year["fcff"] for year in forecast]
    matrices = {
        "wacc_growth": wacc_growth_matrix(
            fcff,
            net_debt,
            shares,
            price,
            ebitda_path=[year["ebitda"] for year in forecast],
            mid_year=bool(assumptions.get("mid_year")),
            base_wacc=wacc.get("wacc"),
            base_growth=assumptions.get("terminal_growth"),
        )
    }
    matrices["exit_multiple"] = exit_multiple_matrix(
        fcff,
        forecast[-1]["ebitda"],
        forecast[-1]["ebit"],
        assumptions.get("exit_metric") or "ebitda",
        net_debt,
        shares,
        price,
        mid_year=bool(assumptions.get("mid_year")),
    )
    growth_base = _first(assumptions.get("revenue_growth"))
    margin_base = _first(assumptions.get("ebitda_margin"))
    if growth_base is not None and margin_base is not None:
        matrices["growth_margin"] = driver_matrix(
            assumptions,
            "revenue_growth",
            "ebitda_margin",
            margins_around(growth_base),
            margins_around(margin_base),
            runner,
            "EBITDA margin",
        )
        matrices["margin_wacc"] = driver_matrix(
            assumptions,
            "ebitda_margin",
            "wacc_override",
            margins_around(margin_base),
            [0.08, 0.09, 0.10, 0.11, 0.12],
            runner,
            "WACC",
        )
    return {"status": "ok", "matrices": matrices}


def _comps(market: MarketDataService, ticker: str, profile: dict, statements: dict, peers: list[str], refresh: bool) -> dict:
    rows = [_snapshot(profile, statements)]
    peer_rows = []
    for peer in peers:
        if peer.upper() == ticker.upper():
            continue
        try:
            loaded = market.load(peer, period_type="annual", refresh=refresh)
            peer_rows.append(_snapshot(loaded["profile"], loaded["statements"]))
        except DataUnavailable as exc:
            peer_rows.append({"ticker": peer, "name": peer, "error": exc.message, "company_type": "operating"})
        except Exception as exc:
            peer_rows.append({"ticker": peer, "name": peer, "error": str(exc), "company_type": "operating"})
    return analyse_comps(rows[0], peer_rows)


def _snapshot(profile: dict, statements: dict) -> dict:
    def line(statement: str, key: str):
        block = (statements.get("statements") or {}).get(statement, {}).get(key) or {}
        values = block.get("values") or []
        return values[-1] if values else None, block.get("kind") or "unavailable"

    revenue, revenue_kind = line("income_statement", "revenue")
    ebitda, ebitda_kind = line("income_statement", "ebitda")
    ebit, ebit_kind = line("income_statement", "ebit")
    net_income, net_income_kind = line("income_statement", "net_income")
    cash, _cash_kind = line("balance_sheet", "cash")
    equity, _equity_kind = line("balance_sheet", "shareholders_equity")
    debt, _debt_kind = line("balance_sheet", "total_debt")
    periods = statements.get("periods") or []
    return {
        "ticker": profile.get("ticker"),
        "name": profile.get("name"),
        "sector": profile.get("sector"),
        "industry": profile.get("industry"),
        "currency": statements.get("currency") or profile.get("currency"),
        "company_type": profile.get("company_type") or "operating",
        "period_end": periods[-1].get("period_end") if periods else None,
        "market_cap": profile.get("market_cap"),
        "enterprise_value": profile.get("enterprise_value"),
        "revenue": revenue,
        "revenue_kind": revenue_kind,
        "ebitda": ebitda,
        "ebitda_kind": ebitda_kind,
        "ebit": ebit,
        "ebit_kind": ebit_kind,
        "net_income": net_income,
        "net_income_kind": net_income_kind,
        "cash": cash,
        "total_debt": debt,
        "equity": equity,
    }


def _clean_peers(peers: list[str]) -> list[str]:
    cleaned = []
    for peer in peers:
        text = str(peer).upper().strip()
        if text and text not in cleaned and len(cleaned) < 8:
            cleaned.append(text)
    return cleaned


def _public_model(model: dict) -> dict:
    published = dict(model)
    forecast = published.get("forecast") or []
    published["forecast_summary"] = [
        {
            "fiscal_label": year.get("fiscal_label"),
            "revenue": year.get("revenue"),
            "ebitda": year.get("ebitda"),
            "ebit": year.get("ebit"),
            "net_income": year.get("net_income"),
            "fcff": year.get("fcff"),
            "cash": year.get("cash"),
            "debt": year.get("debt"),
            "equity": year.get("equity"),
            "balance_difference": year.get("balance_difference"),
        }
        for year in forecast
    ]
    return published


def _sources(profile, statements, prices, risk_free, fx, filings) -> list[dict]:
    rows = [
        {
            "item": "Financial statements",
            "source": statements.get("provider"),
            "retrieved_at": statements.get("retrieved_at"),
            "currency": statements.get("currency"),
            "kind": "demonstration" if statements.get("demonstration") else "vendor",
        },
        {
            "item": "Market data",
            "source": profile.get("source"),
            "retrieved_at": profile.get("retrieved_at"),
            "currency": profile.get("currency"),
            "kind": "demonstration" if profile.get("demonstration") else "vendor",
        },
        {
            "item": "Share price history",
            "source": prices.get("source"),
            "retrieved_at": prices.get("retrieved_at"),
            "currency": prices.get("currency"),
            "kind": "demonstration" if prices.get("demonstration") else "vendor",
        },
    ]
    if risk_free:
        rows.append(
            {
                "item": "Risk-free rate",
                "source": risk_free.get("source"),
                "retrieved_at": risk_free.get("retrieved_at"),
                "kind": risk_free.get("provenance") or "market_data",
                "note": risk_free.get("interpretation"),
            }
        )
    if fx:
        rows.append({"item": "Spot FX", "source": fx.get("source"), "retrieved_at": fx.get("retrieved_at"), "kind": "vendor", "note": fx.get("note")})
    if filings and filings.get("available"):
        rows.append({"item": "US filing index", "source": filings.get("source"), "retrieved_at": filings.get("retrieved_at"), "kind": "reference", "note": filings.get("reason")})
    return rows


def _first(values):
    if isinstance(values, list) and values:
        return values[0]
    return values


def _unique(items: list[str]) -> list[str]:
    seen = set()
    ordered = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered
