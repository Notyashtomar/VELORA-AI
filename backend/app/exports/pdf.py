"""Printable research report. Figures come from the analysis payload."""

from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.ai.analyst import build_research


NAVY = colors.HexColor("#0B1220")
GOLD = colors.HexColor("#C6A36A")
RULE = colors.HexColor("#D6DCE5")
MUTED = colors.HexColor("#526077")


def build_pdf(analysis: dict) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=18 * mm, bottomMargin=16 * mm, title=f"VALORA AI — {analysis.get('ticker')}")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CoverTitle", fontName="Times-Bold", fontSize=22, textColor=NAVY, leading=26))
    styles.add(ParagraphStyle(name="Section", fontName="Times-Bold", fontSize=13, textColor=NAVY, spaceBefore=10, spaceAfter=4))
    styles.add(ParagraphStyle(name="Body", fontName="Times-Roman", fontSize=9, leading=12, textColor=colors.HexColor("#1F2937")))
    styles.add(ParagraphStyle(name="Meta", fontName="Times-Italic", fontSize=8, textColor=MUTED, leading=11))
    story = []
    profile = analysis.get("profile") or {}
    story.append(Paragraph("VALORA AI", styles["CoverTitle"]))
    story.append(Paragraph("Investment analysis worksheet", styles["Meta"]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(_escape(profile.get("name") or analysis.get("ticker")), styles["Section"]))
    story.append(Paragraph(
        _escape(
            f"{analysis.get('ticker')} · {profile.get('exchange') or 'Exchange unavailable'} · {analysis.get('currency') or ''} · "
            f"{analysis.get('basis') or 'consolidated'} · Retrieved {(analysis.get('statements') or {}).get('retrieved_at')}"
        ),
        styles["Meta"],
    ))
    if analysis.get("demonstration"):
        story.append(Paragraph("DEMONSTRATION DATASET. These figures are not a company filing.", styles["Body"]))
    story.append(Spacer(1, 8))
    story.append(_kv_table([
        ("Share price", _num(profile.get("share_price"))),
        ("Market capitalisation", _num(profile.get("market_cap"))),
        ("Enterprise value", _num(profile.get("enterprise_value"))),
        ("Implied share price", _num((analysis.get("dcf") or {}).get("implied_share_price"))),
        ("Upside / downside", _pct((analysis.get("dcf") or {}).get("upside"))),
        ("WACC", _pct((analysis.get("wacc") or {}).get("wacc"))),
        ("Data quality", f"{(analysis.get('quality') or {}).get('grade')} ({(analysis.get('quality') or {}).get('score')})"),
    ]))
    research = build_research(analysis)
    for section in research["sections"]:
        story.append(Paragraph(_escape(section["title"]), styles["Section"]))
        for claim in section["claims"]:
            kind = claim.get("kind") or "note"
            story.append(Paragraph(f"<b>{kind.replace('_', ' ').title()}.</b> {_escape(claim.get('text'))}", styles["Body"]))
            if claim.get("sources"):
                story.append(Paragraph("Source: " + _escape("; ".join(claim["sources"])), styles["Meta"]))
    story.append(PageBreak())
    story.append(Paragraph("Forecast summary", styles["Section"]))
    story.extend(_forecast_table(analysis))
    story.append(Paragraph("Valuation bridge", styles["Section"]))
    bridge = (analysis.get("dcf") or {}).get("bridge") or []
    if bridge:
        data = [["Component", "Value"]] + [[row.get("label"), _num(row.get("value"))] for row in bridge]
        story.append(_data_table(data))
    else:
        story.append(Paragraph(_escape((analysis.get("dcf") or {}).get("reason") or "DCF bridge unavailable."), styles["Body"]))
    story.append(Paragraph("Scenarios", styles["Section"]))
    scenario_rows = [["Case", "Status", "Implied price", "Upside"]]
    for case in (analysis.get("scenarios") or {}).get("cases") or []:
        dcf = case.get("dcf") or {}
        scenario_rows.append([case.get("label"), case.get("status"), _num(dcf.get("implied_share_price")), _pct(dcf.get("upside"))])
    story.append(_data_table(scenario_rows))
    story.append(Paragraph("Sources", styles["Section"]))
    source_rows = [["Item", "Source", "Retrieved", "Kind"]]
    for source in analysis.get("sources") or []:
        source_rows.append([source.get("item"), source.get("source"), source.get("retrieved_at"), source.get("kind")])
    story.append(_data_table(source_rows))
    story.append(Spacer(1, 8))
    story.append(Paragraph(_escape(analysis.get("disclaimer") or ""), styles["Meta"]))
    document.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


def _forecast_table(analysis: dict) -> list:
    forecast = (analysis.get("model") or {}).get("forecast") or []
    if not forecast:
        return [Paragraph("Forecast unavailable.", getSampleStyleSheet()["Normal"])]
    header = ["Metric"] + [year.get("fiscal_label") or "" for year in forecast]
    rows = [header]
    for key, label in (("revenue", "Revenue"), ("ebitda", "EBITDA"), ("net_income", "Net income"), ("fcff", "FCFF")):
        rows.append([label] + [_num(year.get(key)) for year in forecast])
    return [_data_table(rows)]


def _kv_table(pairs: list[tuple[str, str]]) -> Table:
    data = [[label, value] for label, value in pairs]
    table = Table(data, colWidths=[55 * mm, 110 * mm])
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Times-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Times-Roman"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
        ("LINEBELOW", (0, 0), (-1, -2), 0.2, RULE),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _data_table(data: list[list]) -> Table:
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.2, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return table


def _footer(canvas, document) -> None:
    canvas.saveState()
    canvas.setFillColor(GOLD)
    canvas.rect(0, A4[1] - 8 * mm, A4[0], 2 * mm, fill=1, stroke=0)
    canvas.setFillColor(MUTED)
    canvas.setFont("Times-Roman", 8)
    canvas.drawString(16 * mm, 8 * mm, "VALORA AI  ·  Not investment advice")
    canvas.drawRightString(A4[0] - 16 * mm, 8 * mm, f"{document.page}")
    canvas.restoreState()


def _escape(value) -> str:
    text = "" if value is None else str(value)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _num(value) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):,.1f}"
    except (TypeError, ValueError):
        return "—"


def _pct(value) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value) * 100:.1f}%"
    except (TypeError, ValueError):
        return "—"
