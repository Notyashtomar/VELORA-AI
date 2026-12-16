"""Grounded research drafting.

Verified sentences are built from the analysis payload. A language model, when
configured, may add interpretations. Any number in that prose that is not in
the fact pack is marked unsupported and is not treated as a fact.
"""

from __future__ import annotations

import json
import re
from typing import Any

NUMBER_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?%?")


def build_research(analysis: dict, question: str | None = None) -> dict[str, Any]:
    pack = fact_pack(analysis)
    sections = _sections(analysis, pack)
    answer = _answer(question or "", sections, analysis)
    return {
        "mode": "deterministic",
        "question": question,
        "answer": answer,
        "sections": sections,
        "narrative_sections": None,
        "narrative_error": None,
        "unsupported_claims": [],
        "fact_pack": pack,
        "disclaimer": analysis.get("disclaimer"),
    }


def with_language_model(draft: dict, settings) -> dict:
    if not settings.openai_api_key:
        draft["narrative_error"] = "OPENAI_API_KEY is not configured. The research below is limited to verified figures and mechanical observations."
        return draft
    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)
        completion = client.chat.completions.create(
            model=settings.openai_model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You draft research notes for VALORA AI. Use only the JSON fact pack. "
                        "Never introduce a number that is not in the pack. If the pack does not support a conclusion, say so. "
                        "Do not issue a buy, sell or hold rating. Separate interpretation from facts using the kind field. "
                        "Return JSON: {\"sections\":[{\"id\":\"string\",\"title\":\"string\",\"claims\":[{\"text\":\"string\",\"kind\":\"verified_fact|interpretation|insufficient_data\"}]}]}. "
                        "kind verified_fact is allowed only for a restatement of a pack figure. Opinions are interpretation."
                    ),
                },
                {"role": "user", "content": json.dumps({"question": draft.get("question"), "fact_pack": draft["fact_pack"]}, default=str)},
            ],
        )
        payload = json.loads(completion.choices[0].message.content or "{}")
    except Exception as exc:
        draft["narrative_error"] = f"The language model did not return a usable note ({exc}). Verified figures are unchanged."
        return draft

    allowed = _allowed_numbers(draft["fact_pack"])
    cleaned = []
    unsupported = []
    for section in payload.get("sections") or []:
        claims = []
        for claim in section.get("claims") or []:
            text = str(claim.get("text") or "").strip()
            if not text:
                continue
            bad = unknown_numbers(text, allowed)
            kind = claim.get("kind") if claim.get("kind") in {"verified_fact", "interpretation", "insufficient_data"} else "interpretation"
            if bad:
                kind = "insufficient_data"
                text = "Unsupported number removed from verified facts. " + text
                unsupported.append({"text": text, "numbers": bad})
            claims.append({"text": text, "kind": kind, "sources": ["language model constrained to the VALORA fact pack"]})
        if claims:
            cleaned.append({"id": section.get("id") or "narrative", "title": section.get("title") or "Narrative", "claims": claims})
    draft["mode"] = "language_model"
    draft["narrative_sections"] = cleaned
    draft["model"] = settings.openai_model
    draft["unsupported_claims"] = unsupported
    return draft


def fact_pack(analysis: dict) -> dict[str, Any]:
    profile = analysis.get("profile") or {}
    statements = analysis.get("statements") or {}
    periods = statements.get("periods") or []
    model = analysis.get("model") or {}
    dcf = analysis.get("dcf") or {}
    wacc = analysis.get("wacc") or {}
    ratios = []
    for item in (analysis.get("ratios") or {}).get("ratios") or []:
        if item.get("applicability") == "not_meaningful":
            continue
        ratios.append({"key": item["key"], "label": item["label"], "formula": item["formula"], "latest": item.get("latest"), "period": item.get("latest_period_end"), "unit": item.get("unit")})
    return {
        "ticker": analysis.get("ticker"),
        "name": profile.get("name"),
        "sector": profile.get("sector"),
        "industry": profile.get("industry"),
        "company_type": analysis.get("company_type"),
        "currency": analysis.get("currency"),
        "demonstration": analysis.get("demonstration"),
        "statement_provider": statements.get("provider"),
        "statement_retrieved_at": statements.get("retrieved_at"),
        "periods": [period.get("fiscal_label") for period in periods],
        "market": {
            "share_price": profile.get("share_price"),
            "market_cap": profile.get("market_cap"),
            "enterprise_value": profile.get("enterprise_value"),
            "shares_outstanding": profile.get("shares_outstanding"),
            "source": profile.get("source"),
            "retrieved_at": profile.get("retrieved_at"),
        },
        "latest_financials": _latest_financials(statements),
        "ratios": ratios,
        "quality": analysis.get("quality"),
        "assumptions": {
            "method": (analysis.get("assumptions") or {}).get("forecast_method"),
            "provenance": analysis.get("assumption_provenance"),
            "revenue_growth": (analysis.get("assumptions") or {}).get("revenue_growth"),
            "ebitda_margin": (analysis.get("assumptions") or {}).get("ebitda_margin"),
            "terminal_growth": (analysis.get("assumptions") or {}).get("terminal_growth"),
            "equity_risk_premium": (analysis.get("assumptions") or {}).get("equity_risk_premium"),
        },
        "forecast": model.get("forecast_summary"),
        "checks": {
            "balance_sheet": (model.get("checks") or {}).get("balance_sheet", {}).get("ok"),
            "cash_flow": (model.get("checks") or {}).get("cash_flow", {}).get("ok"),
            "forced_plug": model.get("forced_plug"),
        },
        "wacc": {"status": wacc.get("status"), "wacc": wacc.get("wacc"), "cost_of_equity": wacc.get("cost_of_equity"), "missing": wacc.get("missing")},
        "dcf": {
            "status": dcf.get("status"),
            "reason": dcf.get("reason"),
            "enterprise_value": dcf.get("enterprise_value"),
            "equity_value": dcf.get("equity_value"),
            "implied_share_price": dcf.get("implied_share_price"),
            "current_share_price": dcf.get("current_share_price"),
            "upside": dcf.get("upside"),
            "terminal_method": dcf.get("terminal_method"),
        },
        "scenarios": [
            {"name": case.get("name"), "status": case.get("status"), "implied_share_price": (case.get("dcf") or {}).get("implied_share_price"), "upside": (case.get("dcf") or {}).get("upside")}
            for case in (analysis.get("scenarios") or {}).get("cases") or []
        ],
        "warnings": analysis.get("warnings"),
    }


def unknown_numbers(text: str, allowed: list[float]) -> list[str]:
    bad = []
    for match in NUMBER_RE.findall(text):
        percent = match.endswith("%")
        try:
            raw = float(match.replace("%", "").replace(",", ""))
        except ValueError:
            continue
        candidates = [raw, raw / 100] if percent else [raw]
        if not any(_close(candidate, allowed) for candidate in candidates):
            bad.append(match)
    return bad


def _allowed_numbers(pack: dict) -> list[float]:
    found: list[float] = []

    def walk(value: Any) -> None:
        if isinstance(value, bool) or value is None:
            return
        if isinstance(value, (int, float)):
            number = float(value)
            found.extend([number, round(number, 1), round(number, 2), round(number * 100, 1), round(number * 100, 2)])
            return
        if isinstance(value, dict):
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(pack)
    return found


def _close(candidate: float, allowed: list[float]) -> bool:
    return any(abs(candidate - item) <= max(0.06, abs(item) * 0.015) for item in allowed)


def _sections(analysis: dict, pack: dict) -> list[dict]:
    profile = analysis.get("profile") or {}
    name = profile.get("name") or analysis.get("ticker")
    currency = analysis.get("currency") or ""
    source = f"{(analysis.get('statements') or {}).get('provider')} retrieved {(analysis.get('statements') or {}).get('retrieved_at')}"
    market_source = f"{profile.get('source')} retrieved {profile.get('retrieved_at')}"
    dcf = analysis.get("dcf") or {}
    wacc = analysis.get("wacc") or {}
    quality = analysis.get("quality") or {}
    ratios = {item["key"]: item for item in (analysis.get("ratios") or {}).get("ratios") or []}
    flags = _flags(analysis, ratios)

    def fact(text: str, sources: list[str] | None = None) -> dict:
        return {"text": text, "kind": "verified_fact", "sources": sources or [source]}

    def interpretation(text: str) -> dict:
        return {"text": text, "kind": "interpretation", "sources": ["VALORA model output under the stated assumptions"]}

    def missing(text: str) -> dict:
        return {"text": text, "kind": "insufficient_data", "sources": []}

    price = _fmt(profile.get("share_price"))
    market_cap = _fmt(profile.get("market_cap"))
    sections = [
        {
            "id": "executive_summary",
            "title": "Executive Summary",
            "claims": [
                fact(f"{name} ({analysis.get('ticker')}) is classified as {profile.get('sector') or 'an unclassified sector'} / {profile.get('industry') or 'unclassified industry'}. Company type: {analysis.get('company_type')}.", [market_source]),
                fact(f"Last retrieved share price: {price} {currency}. Market capitalisation: {market_cap} {currency}.", [market_source]) if profile.get("share_price") is not None else missing("A current share price was not retrieved."),
                interpretation(_valuation_sentence(dcf, currency)) if dcf.get("status") == "ok" else missing(dcf.get("reason") or "DCF is unavailable."),
            ],
        },
        {
            "id": "business_overview",
            "title": "Business Overview",
            "claims": [
                fact(profile.get("description"), [market_source]) if profile.get("description") else missing("The provider did not return a business description. None was written to fill the gap."),
                missing("Segment revenue is unavailable, so the business mix cannot be quantified from this feed.") if not (analysis.get("segments") or {}).get("available") else fact("Segment revenue was returned by the provider and is attached to the analysis payload."),
            ],
        },
        {"id": "financial_performance", "title": "Financial Performance", "claims": _performance_claims(analysis, source)},
        {"id": "profitability", "title": "Profitability Analysis", "claims": _ratio_claims(ratios, ["gross_margin", "ebitda_margin", "ebit_margin", "net_margin", "roe", "roa", "roic"], source)},
        {"id": "balance_sheet", "title": "Balance Sheet Assessment", "claims": _ratio_claims(ratios, ["current_ratio", "quick_ratio", "cash_ratio", "debt_to_equity"], source) + [fact(f"Data-quality grade is {quality.get('grade')} ({quality.get('score')}/100). Reported balance sheet articulates: {quality.get('balance_sheet_articulates')}.")]},
        {"id": "cash_flow", "title": "Cash Flow Analysis", "claims": _cash_claims(analysis, source)},
        {
            "id": "valuation",
            "title": "Valuation Assessment",
            "claims": [
                fact(f"WACC status: {wacc.get('status')}. WACC: {_pct(wacc.get('wacc'))}. Cost of equity: {_pct(wacc.get('cost_of_equity'))}. Formula: {((wacc.get('formulas') or {}).get('wacc'))}.") if wacc.get("wacc") is not None else missing("WACC was not calculated. " + ", ".join(wacc.get("missing") or [])),
                interpretation(_valuation_sentence(dcf, currency)) if dcf.get("status") == "ok" else missing(dcf.get("reason") or "No valuation bridge is available."),
                fact("Peer multiples are not in this response. Run Comparable Analysis to retrieve them.") if not analysis.get("comps") else fact("Comparable-company output is attached to this analysis. Medians exclude the target."),
            ],
        },
        {"id": "risks", "title": "Key Risks", "claims": flags or [missing("No quantitative red-flag rule fired on the available data. That is not a clean bill of health; it only means these screens did not trigger.")]},
        {"id": "opportunities", "title": "Growth Opportunities", "claims": _growth_claims(analysis, source)},
        {
            "id": "thesis",
            "title": "Investment Thesis",
            "claims": [
                interpretation("The thesis a user can defend from this file is the base-case model versus the last market price, together with the bull and bear assumption sets. It is not a recommendation."),
                interpretation(_valuation_sentence(dcf, currency)) if dcf.get("status") == "ok" else missing("There is no implied price to compare with the market."),
            ],
        },
        {"id": "assumptions", "title": "Key Assumptions", "claims": _assumption_claims(analysis)},
        {
            "id": "conclusion",
            "title": "Conclusion",
            "claims": [
                interpretation("Use the exported model to trace each forecast line to a driver. Where a figure is unavailable, the platform leaves it blank."),
                fact(analysis.get("disclaimer") or "This is not investment advice."),
            ],
        },
    ]
    return sections


def _answer(question: str, sections: list[dict], analysis: dict) -> list[dict]:
    if not question:
        return []
    text = question.lower()
    wanted = set()
    mapping = {
        "healthy": {"balance_sheet", "profitability", "cash_flow", "risks"},
        "risk": {"risks"},
        "red flag": {"risks"},
        "margin": {"profitability", "financial_performance"},
        "ebitda": {"profitability", "financial_performance"},
        "expensive": {"valuation"},
        "valuation": {"valuation", "thesis"},
        "growth": {"financial_performance", "opportunities"},
        "revenue": {"financial_performance", "opportunities"},
        "thesis": {"thesis", "assumptions"},
        "assumption": {"assumptions", "valuation"},
        "cash": {"cash_flow"},
    }
    for token, ids in mapping.items():
        if token in text:
            wanted |= ids
    if not wanted:
        wanted = {"executive_summary", "risks", "valuation"}
    claims = []
    for section in sections:
        if section["id"] in wanted:
            claims.extend(section["claims"][:3])
    if analysis.get("demonstration"):
        claims.insert(0, {"text": "This answer uses the labeled demonstration dataset, not a company filing.", "kind": "verified_fact", "sources": ["demonstration dataset"]})
    return claims


def _performance_claims(analysis: dict, source: str) -> list[dict]:
    statements = analysis.get("statements") or {}
    revenue = ((statements.get("statements") or {}).get("income_statement") or {}).get("revenue") or {}
    values = [value for value in (revenue.get("values") or []) if value is not None]
    periods = statements.get("periods") or []
    claims = []
    if len(values) >= 2 and values[-2]:
        growth = values[-1] / values[-2] - 1
        claims.append({"text": f"Revenue moved from {_fmt(values[-2])} to {_fmt(values[-1])} in the latest two reported periods, a change of {_pct(growth)}. Source field: {revenue.get('source_field')}.", "kind": "verified_fact", "sources": [source]})
    elif values:
        claims.append({"text": f"Latest reported revenue is {_fmt(values[-1])}. A prior period was not available, so growth is not calculated.", "kind": "verified_fact", "sources": [source]})
    else:
        claims.append({"text": "Revenue was not reported, so performance cannot be described.", "kind": "insufficient_data", "sources": []})
    if periods:
        claims.append({"text": f"Reported periods on this pull: {', '.join(period.get('fiscal_label') or '' for period in periods)}. Basis: consolidated. Standalone statements: unavailable.", "kind": "verified_fact", "sources": [source]})
    return claims


def _ratio_claims(ratios: dict, keys: list[str], source: str) -> list[dict]:
    claims = []
    for key in keys:
        item = ratios.get(key)
        if not item:
            continue
        if item.get("applicability") == "not_meaningful":
            claims.append({"text": f"{item['label']} is not meaningful for this institution. Formula that was withheld from the primary view: {item['formula']}.", "kind": "insufficient_data", "sources": []})
            continue
        if item.get("latest") is None:
            claims.append({"text": f"{item['label']} is unavailable. Formula: {item['formula']}.", "kind": "insufficient_data", "sources": []})
            continue
        unit = item.get("unit")
        shown = _pct(item["latest"]) if unit == "percent" else _fmt(item["latest"], digits=2) + "x"
        claims.append({"text": f"{item['label']} is {shown} for {item.get('latest_period_end')}. Formula: {item['formula']}.", "kind": "derived", "sources": [source]})
    return claims or [{"text": "No ratio in this group could be calculated.", "kind": "insufficient_data", "sources": []}]


def _cash_claims(analysis: dict, source: str) -> list[dict]:
    cash = ((analysis.get("statements") or {}).get("statements") or {}).get("cash_flow") or {}
    fcf = (cash.get("free_cash_flow") or {}).get("values") or []
    latest = next((value for value in reversed(fcf) if value is not None), None)
    claims = []
    if latest is None:
        claims.append({"text": "Free cash flow was not available for the latest reported period.", "kind": "insufficient_data", "sources": []})
    else:
        claims.append({"text": f"Latest reported free cash flow is {_fmt(latest)}. Kind: {(cash.get('free_cash_flow') or {}).get('kind')}.", "kind": "verified_fact", "sources": [source]})
    summary = (analysis.get("model") or {}).get("forecast_summary") or []
    if summary:
        claims.append({"text": f"Forecast unlevered FCFF by year: {', '.join(_fmt(year.get('fcff')) for year in summary)}. Formula: EBIT × (1 − tax rate) + D&A − capex − change in NWC.", "kind": "derived", "sources": ["VALORA three-statement forecast"]})
    checks = (analysis.get("model") or {}).get("checks") or {}
    if checks:
        claims.append({"text": f"Forecast cash-flow reconciliation passed: {checks.get('cash_flow', {}).get('ok')}. Balance-sheet identity passed: {checks.get('balance_sheet', {}).get('ok')}.", "kind": "derived", "sources": ["VALORA model checks"]})
    return claims


def _growth_claims(analysis: dict, source: str) -> list[dict]:
    stats = analysis.get("assumption_statistics") or {}
    claims = []
    if stats.get("cagr") is not None:
        claims.append({"text": f"Historical revenue CAGR over the retrieved periods is {_pct(stats['cagr'])}. Formula: (ending / starting) ^ (1 / years) − 1.", "kind": "derived", "sources": [source]})
    else:
        claims.append({"text": "A revenue CAGR could not be calculated from the retrieved history.", "kind": "insufficient_data", "sources": []})
    if stats.get("last_yoy") is not None:
        claims.append({"text": f"Latest year-on-year revenue change is {_pct(stats['last_yoy'])}.", "kind": "derived", "sources": [source]})
    claims.append({"text": "No external growth opportunity, such as a market-size estimate, was retrieved. None is inferred here.", "kind": "insufficient_data", "sources": []})
    return claims


def _assumption_claims(analysis: dict) -> list[dict]:
    assumptions = analysis.get("assumptions") or {}
    provenance = analysis.get("assumption_provenance") or {}
    claims = [
        {"text": f"Forecast method: {assumptions.get('forecast_method')}. Revenue growth provenance: {provenance.get('revenue_growth')}.", "kind": "verified_fact", "sources": ["VALORA assumption register"]},
        {"text": "Equity risk premium and terminal growth are editable assumptions. They are not vendor market data unless a source is shown on the WACC panel.", "kind": "verified_fact", "sources": ["VALORA assumption register"]},
        {"text": "The sensitivity matrices show how equity value changes when WACC, terminal growth, revenue growth, EBITDA margin or the exit multiple moves. Those cells are calculated, not reported.", "kind": "derived", "sources": ["VALORA sensitivity engine"]},
    ]
    return claims


def _flags(analysis: dict, ratios: dict) -> list[dict]:
    flags = []
    quality = analysis.get("quality") or {}
    if quality.get("balance_sheet_articulates") is False:
        flags.append({"text": "The latest reported balance sheet does not articulate within 1% of assets. See the data-quality panel.", "kind": "verified_fact", "sources": ["VALORA quality checks"]})
    if quality.get("grade") in {"Limited", "Poor"}:
        flags.append({"text": f"Data-quality grade is {quality.get('grade')}. Conclusions that need missing lines should not be forced.", "kind": "verified_fact", "sources": ["VALORA quality checks"]})
    stats = analysis.get("assumption_statistics") or {}
    if stats.get("last_yoy") is not None and stats["last_yoy"] < 0:
        flags.append({"text": f"Latest reported revenue change is negative ({_pct(stats['last_yoy'])}).", "kind": "derived", "sources": ["retrieved revenue"]})
    for key, threshold, label in (("net_debt_to_ebitda", 4, "above 4x"), ("current_ratio", 1, "below 1x")):
        item = ratios.get(key)
        if not item or item.get("applicability") == "not_meaningful" or item.get("latest") is None:
            continue
        if key == "net_debt_to_ebitda" and item["latest"] > threshold:
            flags.append({"text": f"{item['label']} is {_fmt(item['latest'], 2)}x, {label}. Formula: {item['formula']}.", "kind": "derived", "sources": ["VALORA ratios"]})
        if key == "current_ratio" and item["latest"] < threshold:
            flags.append({"text": f"{item['label']} is {_fmt(item['latest'], 2)}x, {label}. Formula: {item['formula']}.", "kind": "derived", "sources": ["VALORA ratios"]})
    ebitda = ratios.get("ebitda_margin")
    if ebitda and ebitda.get("applicability") != "not_meaningful":
        series = [point for point in ebitda.get("series") or [] if point.get("value") is not None]
        if len(series) >= 2 and series[-1]["value"] + 0.02 < series[-2]["value"]:
            flags.append({"text": f"EBITDA margin fell from {_pct(series[-2]['value'])} to {_pct(series[-1]['value'])}. Formula: {ebitda['formula']}. The feed does not identify the operational cause.", "kind": "derived", "sources": ["VALORA ratios"]})
    cash = ((analysis.get("statements") or {}).get("statements") or {}).get("cash_flow") or {}
    fcf_values = [value for value in ((cash.get("free_cash_flow") or {}).get("values") or []) if value is not None]
    if fcf_values and fcf_values[-1] < 0:
        flags.append({"text": f"Latest reported free cash flow is negative ({_fmt(fcf_values[-1])}).", "kind": "verified_fact", "sources": ["retrieved cash flow statement"]})
    return flags


def _valuation_sentence(dcf: dict, currency: str) -> str:
    upside = dcf.get("upside")
    upside_text = "not available" if upside is None else _pct(upside)
    return (
        f"Base-case implied share price is {_fmt(dcf.get('implied_share_price'))} {currency} against the last market price of {_fmt(dcf.get('current_share_price'))} {currency}. "
        f"Difference: {upside_text}. Enterprise value {_fmt(dcf.get('enterprise_value'))}. Equity value {_fmt(dcf.get('equity_value'))}. "
        "This is a model output under the stated assumptions, not a published price target."
    )


def _latest_financials(statements: dict) -> dict:
    output = {}
    for statement, keys in {
        "income_statement": ["revenue", "ebitda", "ebit", "net_income"],
        "balance_sheet": ["cash", "total_debt", "total_assets", "shareholders_equity"],
        "cash_flow": ["operating_cash_flow", "capex", "free_cash_flow"],
    }.items():
        for key in keys:
            block = ((statements.get("statements") or {}).get(statement) or {}).get(key) or {}
            values = block.get("values") or []
            output[key] = {"value": values[-1] if values else None, "kind": block.get("kind"), "source_field": block.get("source_field")}
    return output


def _fmt(value: Any, digits: int = 1) -> str:
    if value is None:
        return "unavailable"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "unavailable"
    return f"{number:,.{digits}f}"


def _pct(value: Any) -> str:
    if value is None:
        return "unavailable"
    try:
        return f"{float(value) * 100:.1f}%"
    except (TypeError, ValueError):
        return "unavailable"
