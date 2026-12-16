"""CSV export of reported lines, ratios, forecast and valuation bridge."""

from __future__ import annotations

import csv
import io
import zipfile


def build_csv_zip(analysis: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("statements.csv", _statements(analysis))
        archive.writestr("ratios.csv", _ratios(analysis))
        archive.writestr("forecast.csv", _forecast(analysis))
        archive.writestr("valuation.csv", _valuation(analysis))
        archive.writestr("sources.csv", _sources(analysis))
    return buffer.getvalue()


def _statements(analysis: dict) -> str:
    statements = analysis.get("statements") or {}
    periods = [period.get("fiscal_label") for period in statements.get("periods") or []]
    rows = [["statement", "line", "kind", "source_field", "currency", *periods]]
    for name, lines in (statements.get("statements") or {}).items():
        for key, line in lines.items():
            rows.append([name, line.get("label") or key, line.get("kind"), line.get("source_field"), statements.get("currency"), *(line.get("values") or [])])
    return _render(rows)


def _ratios(analysis: dict) -> str:
    rows = [["key", "label", "category", "formula", "applicability", "latest", "latest_period"]]
    for item in (analysis.get("ratios") or {}).get("ratios") or []:
        rows.append([item.get("key"), item.get("label"), item.get("category"), item.get("formula"), item.get("applicability"), item.get("latest"), item.get("latest_period_end")])
    return _render(rows)


def _forecast(analysis: dict) -> str:
    forecast = (analysis.get("model") or {}).get("forecast") or []
    rows = [["metric", *[year.get("fiscal_label") for year in forecast]]]
    for key in ("revenue", "ebitda", "ebit", "net_income", "fcff", "cash", "debt", "equity", "balance_difference"):
        rows.append([key, *[year.get(key) for year in forecast]])
    return _render(rows)


def _valuation(analysis: dict) -> str:
    dcf = analysis.get("dcf") or {}
    wacc = analysis.get("wacc") or {}
    rows = [
        ["metric", "value", "kind"],
        ["wacc", wacc.get("wacc"), wacc.get("source")],
        ["enterprise_value", dcf.get("enterprise_value"), "derived"],
        ["equity_value", dcf.get("equity_value"), "derived"],
        ["implied_share_price", dcf.get("implied_share_price"), "derived"],
        ["upside", dcf.get("upside"), "derived"],
        ["dcf_status", dcf.get("status"), dcf.get("reason")],
    ]
    for case in (analysis.get("scenarios") or {}).get("cases") or []:
        rows.append([f"{case.get('name')}_price", (case.get("dcf") or {}).get("implied_share_price"), "scenario_assumption"])
    return _render(rows)


def _sources(analysis: dict) -> str:
    rows = [["item", "source", "retrieved_at", "currency", "kind", "note"]]
    for source in analysis.get("sources") or []:
        rows.append([source.get("item"), source.get("source"), source.get("retrieved_at"), source.get("currency"), source.get("kind"), source.get("note")])
    rows.append(["disclaimer", analysis.get("disclaimer"), "", "", "policy", ""])
    return _render(rows)


def _render(rows: list[list]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerows(rows)
    return buffer.getvalue()
