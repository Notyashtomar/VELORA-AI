"""Workbook export.

Historical figures are values. Forecast, WACC, discounting and the balance
check are Excel formulas. Blue font marks inputs. A separate sheet stores the
Python engine's results so a reviewer can compare the two.
"""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.properties import CalcProperties

INPUT_FONT = Font(name="Calibri", size=10, color="0000FF")
FORMULA_FONT = Font(name="Calibri", size=10, color="000000")
LABEL_FONT = Font(name="Calibri", size=10, color="1F2937")
HEADER_FILL = PatternFill("solid", fgColor="0B1220")
HEADER_FONT = Font(name="Calibri", size=10, color="F8FAFC", bold=True)
INPUT_FILL = PatternFill("solid", fgColor="FFF4CC")
SECTION_FILL = PatternFill("solid", fgColor="E8EEF7")
THIN = Border(
    left=Side(style="thin", color="D6DCE5"),
    right=Side(style="thin", color="D6DCE5"),
    top=Side(style="thin", color="D6DCE5"),
    bottom=Side(style="thin", color="D6DCE5"),
)


def build_workbook(analysis: dict, unit: str = "auto") -> bytes:
    scale, unit_label = _scale(analysis.get("currency"), unit)
    book = Workbook()
    book.calculation = CalcProperties(fullCalcOnLoad=True)
    _cover(book.active, analysis, scale, unit_label)
    _assumptions(book.create_sheet("Assumptions"), analysis, scale, unit_label)
    _forecast(book.create_sheet("Forecast"), analysis)
    _dcf(book.create_sheet("DCF"))
    _checks(book.create_sheet("Checks"))
    _historical(book.create_sheet("Historical"), analysis, scale)
    _audit(book.create_sheet("Engine Audit"), analysis, scale)
    _sources(book.create_sheet("Sources"), analysis, scale, unit_label)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _cover(sheet, analysis: dict, scale: float, unit_label: str) -> None:
    sheet.title = "Cover"
    profile = analysis.get("profile") or {}
    sheet["A1"] = "VALORA AI"
    sheet["A1"].font = Font(name="Calibri", size=20, bold=True, color="0B1220")
    sheet["A2"] = "Integrated historical statements, forecast and DCF"
    rows = [
        ("Company", profile.get("name")),
        ("Ticker", analysis.get("ticker")),
        ("Currency", analysis.get("currency")),
        ("Native currency", analysis.get("native_currency")),
        ("Unit", unit_label),
        ("Scale", scale),
        ("Statement basis", analysis.get("basis")),
        ("Provider", (analysis.get("statements") or {}).get("provider")),
        ("Retrieved", (analysis.get("statements") or {}).get("retrieved_at")),
        ("Demonstration dataset", "YES" if analysis.get("demonstration") else "NO"),
        ("Disclaimer", analysis.get("disclaimer")),
    ]
    for index, (label, value) in enumerate(rows, start=4):
        sheet.cell(index, 1, label).font = LABEL_FONT
        sheet.cell(index, 2, value).font = FORMULA_FONT
    sheet.column_dimensions["A"].width = 28
    sheet.column_dimensions["B"].width = 88
    sheet["A18"] = "Forecast years, WACC, the discount factors and the balance-sheet check on the Forecast and DCF sheets are formulas. Blue cells on Assumptions are inputs."
    sheet["A19"] = "Cash in the forecast is the cash-flow statement plus an explicit revolver. Nothing is forced through an unnamed plug."


def _assumptions(sheet, analysis: dict, scale: float, unit_label: str) -> None:
    sheet["A1"] = "Inputs"
    sheet["A1"].font = HEADER_FONT
    sheet["A1"].fill = HEADER_FILL
    sheet["C1"] = unit_label
    sheet["A2"] = "Scale (divide absolute currency by this figure)"
    _input(sheet, "C2", scale, "0")
    model = analysis.get("model") or {}
    base = model.get("base") or {}
    assumptions = analysis.get("assumptions") or {}
    profile = analysis.get("profile") or {}
    singles = [
        (3, "Interest rate", assumptions.get("interest_rate"), "0.00%"),
        (4, "Minimum cash", _div(assumptions.get("min_cash"), scale), "#,##0.00"),
        (5, "Share count", assumptions.get("share_count"), "#,##0.00"),
        (6, "Risk-free rate", assumptions.get("risk_free_rate"), "0.00%"),
        (7, "Beta", assumptions.get("beta"), "0.00"),
        (8, "Equity risk premium", assumptions.get("equity_risk_premium"), "0.00%"),
        (9, "Pre-tax cost of debt", assumptions.get("cost_of_debt") if assumptions.get("cost_of_debt") is not None else assumptions.get("interest_rate"), "0.00%"),
        (10, "WACC tax rate", _first(assumptions.get("wacc_tax_rate") if assumptions.get("wacc_tax_rate") is not None else assumptions.get("tax_rate")), "0.00%"),
        (11, "Terminal growth", assumptions.get("terminal_growth"), "0.00%"),
        (12, "Market equity value", _div(profile.get("market_cap"), scale), "#,##0.00"),
        (13, "Book debt value", _div(base.get("debt"), scale), "#,##0.00"),
        (14, "Latest net debt (debt − cash)", _div(None if base.get("debt") is None or base.get("cash") is None else base["debt"] - base["cash"], scale), "#,##0.00"),
        (15, "Receivables identified (1/0)", 1 if (base.get("identified") or {}).get("accounts_receivable") else 0, "0"),
        (16, "Inventory identified (1/0)", 1 if (base.get("identified") or {}).get("inventory") else 0, "0"),
        (17, "PPE identified (1/0)", 1 if (base.get("identified") or {}).get("net_ppe") else 0, "0"),
        (18, "Payables identified (1/0)", 1 if (base.get("identified") or {}).get("accounts_payable") else 0, "0"),
    ]
    for row, label, value, fmt in singles:
        sheet.cell(row, 1, label).font = LABEL_FONT
        _input(sheet, f"C{row}", 0 if value is None else value, fmt)
    sheet["A20"] = "Driver"
    sheet["A20"].font = HEADER_FONT
    sheet["A20"].fill = HEADER_FILL
    drivers = [
        (21, "Revenue growth", assumptions.get("revenue_growth"), "0.00%"),
        (22, "Gross margin", assumptions.get("gross_margin"), "0.00%"),
        (23, "EBITDA margin", assumptions.get("ebitda_margin"), "0.00%"),
        (24, "D&A % of sales", assumptions.get("da_pct_sales"), "0.00%"),
        (25, "Capex % of sales", assumptions.get("capex_pct_sales"), "0.00%"),
        (26, "Tax rate", assumptions.get("tax_rate"), "0.00%"),
        (27, "DSO", assumptions.get("dso"), "0.0"),
        (28, "DIO", assumptions.get("dio"), "0.0"),
        (29, "DPO", assumptions.get("dpo"), "0.0"),
        (30, "Dividend payout", assumptions.get("payout"), "0.00%"),
        (31, "Debt repayment", _scale_list(assumptions.get("debt_repayment"), scale), "#,##0.00"),
        (32, "New debt", _scale_list(assumptions.get("new_debt"), scale), "#,##0.00"),
    ]
    for column, label in enumerate(["Y1", "Y2", "Y3", "Y4", "Y5"], start=3):
        cell = sheet.cell(20, column, label)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
    for row, label, values, fmt in drivers:
        sheet.cell(row, 1, label).font = LABEL_FONT
        series = list(values or [None] * 5)
        for offset in range(5):
            value = series[offset] if offset < len(series) else None
            _input(sheet, f"{get_column_letter(3 + offset)}{row}", value, fmt)
    openings = [
        (34, "Opening revenue", base.get("revenue")),
        (35, "Opening cash", base.get("cash")),
        (36, "Opening receivables", base.get("ar")),
        (37, "Opening inventory", base.get("inventory")),
        (38, "Opening net PPE", base.get("ppe")),
        (39, "Opening residual assets", base.get("residual_assets")),
        (40, "Opening payables", base.get("ap")),
        (41, "Opening funded debt", base.get("debt")),
        (42, "Opening residual liabilities", base.get("residual_liabilities")),
        (43, "Opening equity", base.get("equity")),
        (44, "Opening unclassified", base.get("unclassified")),
        (45, "Opening revolver", 0),
    ]
    sheet["A33"] = "Opening position (scaled)"
    sheet["A33"].fill = SECTION_FILL
    for row, label, value in openings:
        sheet.cell(row, 1, label).font = LABEL_FONT
        _input(sheet, f"C{row}", _div(value, scale), "#,##0.00")
    sheet.column_dimensions["A"].width = 42
    for column in range(3, 8):
        sheet.column_dimensions[get_column_letter(column)].width = 14
    if model.get("status") != "ok":
        sheet["A47"] = "Forecast status: blocked. Missing: " + ", ".join(model.get("missing") or [])


def _forecast(sheet, analysis: dict) -> None:
    sheet["A1"] = "Integrated forecast"
    sheet["A1"].font = HEADER_FONT
    sheet["A1"].fill = HEADER_FILL
    model = analysis.get("model") or {}
    base = model.get("base") or {}
    headers = ["Line", base.get("fiscal_label") or "Latest", "Y1", "Y2", "Y3", "Y4", "Y5"]
    for column, header in enumerate(headers, start=1):
        cell = sheet.cell(3, column, header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
    labels = {
        5: "Revenue",
        6: "COGS",
        7: "Gross profit",
        8: "Operating expenses ex D&A",
        9: "EBITDA",
        10: "Depreciation and amortisation",
        11: "EBIT",
        12: "Interest",
        13: "Profit before tax",
        14: "Tax",
        15: "Net income",
        17: "Cash",
        18: "Receivables",
        19: "Inventory",
        20: "Net PPE",
        21: "Unallocated investment",
        22: "Residual assets",
        23: "Total assets",
        25: "Payables",
        26: "Funded debt",
        27: "Revolver",
        28: "Residual liabilities",
        29: "Total liabilities",
        30: "Equity",
        31: "Unclassified residual",
        32: "Liabilities and equity",
        33: "Balance difference",
        35: "Dividends",
        36: "Capital expenditure",
        37: "Cash from operations",
        38: "Cash from investing",
        39: "Financing before revolver",
        40: "Cash before revolver",
        42: "Net working capital",
        43: "Change in NWC",
        44: "Unlevered FCFF",
    }
    for row, label in labels.items():
        sheet.cell(row, 1, label).font = LABEL_FONT
        sheet.cell(row, 1).fill = SECTION_FILL if row in {5, 17, 23, 33, 44} else PatternFill()
    if model.get("status") != "ok":
        sheet["A46"] = "The formula forecast is not populated because the engine forecast is blocked."
        return
    # Year 0 links to opening inputs.
    links = {5: 34, 17: 35, 18: 36, 19: 37, 20: 38, 22: 39, 25: 40, 26: 41, 28: 42, 30: 43, 31: 44, 27: 45}
    for row, source in links.items():
        _formula(sheet, f"B{row}", f"=Assumptions!C{source}", "#,##0.00")
    _formula(sheet, "B21", "=0", "#,##0.00")
    _formula(sheet, "B23", "=B17+B18+B19+B20+B21+B22", "#,##0.00")
    _formula(sheet, "B29", "=B25+B26+B27+B28", "#,##0.00")
    _formula(sheet, "B32", "=B29+B30+B31", "#,##0.00")
    _formula(sheet, "B33", "=B23-B32", "#,##0.00")
    _formula(sheet, "B42", "=B18+B19-B25", "#,##0.00")
    for index, column in enumerate(["C", "D", "E", "F", "G"], start=3):
        previous = get_column_letter(index - 1)
        driver = get_column_letter(index)
        _formula(sheet, f"{column}5", f"={previous}5*(1+Assumptions!{driver}21)", "#,##0.00")
        _formula(sheet, f"{column}7", f"={column}5*Assumptions!{driver}22", "#,##0.00")
        _formula(sheet, f"{column}6", f"={column}5-{column}7", "#,##0.00")
        _formula(sheet, f"{column}9", f"={column}5*Assumptions!{driver}23", "#,##0.00")
        _formula(sheet, f"{column}8", f"={column}7-{column}9", "#,##0.00")
        _formula(sheet, f"{column}10", f"=IF(Assumptions!{driver}24=\"\",{previous}10,{column}5*Assumptions!{driver}24)", "#,##0.00")
        _formula(sheet, f"{column}11", f"={column}9-{column}10", "#,##0.00")
        _formula(sheet, f"{column}12", f"=({previous}26+{previous}27)*Assumptions!$C$3", "#,##0.00")
        _formula(sheet, f"{column}13", f"={column}11-{column}12", "#,##0.00")
        _formula(sheet, f"{column}14", f"=IF({column}13>0,{column}13*Assumptions!{driver}26,0)", "#,##0.00")
        _formula(sheet, f"{column}15", f"={column}13-{column}14", "#,##0.00")
        _formula(sheet, f"{column}36", f"=IF(Assumptions!{driver}25=\"\",0,{column}5*Assumptions!{driver}25)", "#,##0.00")
        _formula(sheet, f"{column}18", f"=IF(OR(Assumptions!$C$15=0,Assumptions!{driver}27=\"\"),{previous}18,{column}5*Assumptions!{driver}27/365)", "#,##0.00")
        _formula(sheet, f"{column}19", f"=IF(OR(Assumptions!$C$16=0,Assumptions!{driver}28=\"\",{column}6<=0),{previous}19,{column}6*Assumptions!{driver}28/365)", "#,##0.00")
        _formula(sheet, f"{column}25", f"=IF(OR(Assumptions!$C$18=0,Assumptions!{driver}29=\"\",{column}6<=0),{previous}25,{column}6*Assumptions!{driver}29/365)", "#,##0.00")
        _formula(sheet, f"{column}20", f"=IF(Assumptions!$C$17=1,{previous}20+{column}36-{column}10,0)", "#,##0.00")
        _formula(sheet, f"{column}21", f"=IF(Assumptions!$C$17=1,0,{previous}21+{column}36-{column}10)", "#,##0.00")
        _formula(sheet, f"{column}22", f"={previous}22", "#,##0.00")
        _formula(sheet, f"{column}26", f"={previous}26+IF(Assumptions!{driver}32=\"\",0,Assumptions!{driver}32)-MIN(IF(Assumptions!{driver}31=\"\",0,Assumptions!{driver}31),{previous}26)", "#,##0.00")
        _formula(sheet, f"{column}28", f"={previous}28", "#,##0.00")
        _formula(sheet, f"{column}31", f"={previous}31", "#,##0.00")
        _formula(sheet, f"{column}35", f"=MAX({column}15,0)*IF(Assumptions!{driver}30=\"\",0,Assumptions!{driver}30)", "#,##0.00")
        _formula(sheet, f"{column}30", f"={previous}30+{column}15-{column}35", "#,##0.00")
        _formula(sheet, f"{column}37", f"={column}15+{column}10-({column}18-{previous}18)-({column}19-{previous}19)+({column}25-{previous}25)-({column}22-{previous}22)+({column}28-{previous}28)", "#,##0.00")
        _formula(sheet, f"{column}38", f"=-{column}36", "#,##0.00")
        _formula(sheet, f"{column}39", f"=({column}26-{previous}26)-{column}35", "#,##0.00")
        _formula(sheet, f"{column}40", f"={previous}17+{column}37+{column}38+{column}39", "#,##0.00")
        _formula(sheet, f"{column}27", f"={previous}27+MAX(0,Assumptions!$C$4-{column}40)-MIN({previous}27,MAX(0,{column}40-Assumptions!$C$4))", "#,##0.00")
        _formula(sheet, f"{column}17", f"={column}40+({column}27-{previous}27)", "#,##0.00")
        _formula(sheet, f"{column}23", f"={column}17+{column}18+{column}19+{column}20+{column}21+{column}22", "#,##0.00")
        _formula(sheet, f"{column}29", f"={column}25+{column}26+{column}27+{column}28", "#,##0.00")
        _formula(sheet, f"{column}32", f"={column}29+{column}30+{column}31", "#,##0.00")
        _formula(sheet, f"{column}33", f"={column}23-{column}32", "#,##0.00")
        _formula(sheet, f"{column}42", f"={column}18+{column}19-{column}25", "#,##0.00")
        _formula(sheet, f"{column}43", f"={column}42-{previous}42", "#,##0.00")
        _formula(sheet, f"{column}44", f"={column}11*(1-Assumptions!{driver}26)+{column}10-{column}36-{column}43", "#,##0.00")
    sheet.column_dimensions["A"].width = 36
    for column in range(2, 8):
        sheet.column_dimensions[get_column_letter(column)].width = 16
    sheet.freeze_panes = "B4"


def _dcf(sheet) -> None:
    sheet["A1"] = "DCF"
    sheet["A1"].font = HEADER_FONT
    sheet["A1"].fill = HEADER_FILL
    sheet["A3"] = "WACC"
    _formula(sheet, "C3", "=IF((Assumptions!C12+Assumptions!C13)<=0,\"\",Assumptions!C12/(Assumptions!C12+Assumptions!C13)*(Assumptions!C6+Assumptions!C7*Assumptions!C8)+Assumptions!C13/(Assumptions!C12+Assumptions!C13)*Assumptions!C9*(1-Assumptions!C10))", "0.00%")
    sheet["A4"] = "Cost of equity"
    _formula(sheet, "C4", "=Assumptions!C6+Assumptions!C7*Assumptions!C8", "0.00%")
    sheet["A6"] = "Year"
    for index, column in enumerate(["C", "D", "E", "F", "G"], start=1):
        sheet.cell(6, index + 2, index).font = HEADER_FONT
        _formula(sheet, f"{column}7", f"=Forecast!{column}44", "#,##0.00")
        _formula(sheet, f"{column}8", f"=1/(1+$C$3)^{index}", "0.000")
        _formula(sheet, f"{column}9", f"={column}7*{column}8", "#,##0.00")
    sheet["A7"] = "FCFF"
    sheet["A8"] = "Discount factor"
    sheet["A9"] = "Present value"
    sheet["A11"] = "PV of explicit FCFF"
    _formula(sheet, "C11", "=SUM(C9:G9)", "#,##0.00")
    sheet["A12"] = "Terminal value (Gordon)"
    _formula(sheet, "C12", "=IF(OR(C3=\"\",C3<=Assumptions!C11),\"WACC must exceed g\",G7*(1+Assumptions!C11)/(C3-Assumptions!C11))", "#,##0.00")
    sheet["A13"] = "PV of terminal value"
    _formula(sheet, "C13", "=IF(ISNUMBER(C12),C12*G8,\"\")", "#,##0.00")
    sheet["A14"] = "Enterprise value"
    _formula(sheet, "C14", "=IF(ISNUMBER(C13),C11+C13,\"\")", "#,##0.00")
    sheet["A15"] = "Less net debt"
    _formula(sheet, "C15", "=Assumptions!C14", "#,##0.00")
    sheet["A16"] = "Equity value"
    _formula(sheet, "C16", "=IF(ISNUMBER(C14),C14-C15,\"\")", "#,##0.00")
    sheet["A17"] = "Implied share price"
    _formula(sheet, "C17", "=IF(OR(NOT(ISNUMBER(C16)),Assumptions!C5<=0),\"\",C16*Assumptions!C2/Assumptions!C5)", "#,##0.00")
    sheet["A19"] = "Equity value and price convert the scaled sheet back to absolute currency by multiplying by the scale. Net debt is latest reported book net debt."
    sheet.column_dimensions["A"].width = 32
    sheet.column_dimensions["C"].width = 22


def _checks(sheet) -> None:
    sheet["A1"] = "Checks"
    sheet["A1"].font = HEADER_FONT
    sheet["A1"].fill = HEADER_FILL
    sheet["A3"] = "Forecast balance difference (must be ~0)"
    for index, column in enumerate(["C", "D", "E", "F", "G"], start=1):
        _formula(sheet, f"{get_column_letter(index + 2)}4", f"=Forecast!{column}33", "0.00")
    sheet["A4"] = "Difference"
    sheet["A6"] = "A non-zero difference is reported. This sheet does not overwrite it."
    sheet.column_dimensions["A"].width = 52


def _historical(sheet, analysis: dict, scale: float) -> None:
    statements = analysis.get("statements") or {}
    periods = statements.get("periods") or []
    sheet["A1"] = "Reported statements"
    sheet["A1"].font = HEADER_FONT
    sheet["A1"].fill = HEADER_FILL
    sheet["A2"] = f"Values divided by {scale:g}. Kind and source field are retained. Missing cells are blank."
    sheet["A3"] = "Statement"
    sheet["B3"] = "Line"
    sheet["C3"] = "Kind"
    sheet["D3"] = "Source field"
    for index, period in enumerate(periods):
        cell = sheet.cell(3, 5 + index, period.get("fiscal_label"))
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
    row = 4
    for statement_name, lines in (statements.get("statements") or {}).items():
        for key, line in lines.items():
            if key in {"ordinary_shares", "diluted_shares"}:
                continue
            sheet.cell(row, 1, statement_name)
            sheet.cell(row, 2, line.get("label") or key)
            sheet.cell(row, 3, line.get("kind"))
            sheet.cell(row, 4, line.get("source_field"))
            for index, value in enumerate(line.get("values") or []):
                if value is not None:
                    cell = sheet.cell(row, 5 + index, float(value) / scale)
                    cell.number_format = "#,##0.00"
                    cell.font = FORMULA_FONT
            row += 1
    sheet.column_dimensions["B"].width = 36
    sheet.column_dimensions["D"].width = 42


def _audit(sheet, analysis: dict, scale: float) -> None:
    sheet["A1"] = "Python engine forecast (values, for comparison with the formula sheet)"
    sheet["A1"].font = HEADER_FONT
    sheet["A1"].fill = HEADER_FILL
    forecast = (analysis.get("model") or {}).get("forecast") or []
    headers = ["Line"] + [year.get("fiscal_label") for year in forecast]
    for column, header in enumerate(headers, start=1):
        cell = sheet.cell(3, column, header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
    keys = ["revenue", "ebitda", "ebit", "net_income", "fcff", "cash", "debt", "equity", "balance_difference"]
    for row, key in enumerate(keys, start=4):
        sheet.cell(row, 1, key).font = LABEL_FONT
        for column, year in enumerate(forecast, start=2):
            value = year.get(key)
            if value is not None:
                cell = sheet.cell(row, column, float(value) / scale)
                cell.number_format = "#,##0.00"
    sheet.column_dimensions["A"].width = 24


def _sources(sheet, analysis: dict, scale: float, unit_label: str) -> None:
    sheet["A1"] = "Sources and assumptions"
    sheet["A1"].font = HEADER_FONT
    sheet["A1"].fill = HEADER_FILL
    sheet["A3"] = "Item"
    sheet["B3"] = "Source"
    sheet["C3"] = "Retrieved"
    sheet["D3"] = "Kind"
    for index, source in enumerate(analysis.get("sources") or [], start=4):
        sheet.cell(index, 1, source.get("item"))
        sheet.cell(index, 2, source.get("source"))
        sheet.cell(index, 3, source.get("retrieved_at"))
        sheet.cell(index, 4, source.get("kind"))
    start = 4 + len(analysis.get("sources") or []) + 2
    sheet.cell(start, 1, "Display unit").font = LABEL_FONT
    sheet.cell(start, 2, unit_label)
    sheet.cell(start + 1, 1, "Scale")
    sheet.cell(start + 1, 2, scale)
    provenance = analysis.get("assumption_provenance") or {}
    sheet.cell(start + 3, 1, "Assumption").font = HEADER_FONT
    sheet.cell(start + 3, 2, "Provenance").font = HEADER_FONT
    for offset, (key, value) in enumerate(provenance.items()):
        if isinstance(value, (str, int, float)):
            sheet.cell(start + 4 + offset, 1, key)
            sheet.cell(start + 4 + offset, 2, value)
    for warning_index, warning in enumerate(analysis.get("warnings") or []):
        sheet.cell(start + 4 + len(provenance) + 2 + warning_index, 1, warning)
    sheet.column_dimensions["A"].width = 36
    sheet.column_dimensions["B"].width = 64


def _formula(sheet, coordinate: str, formula: str, fmt: str) -> None:
    cell = sheet[coordinate]
    cell.value = formula
    cell.font = FORMULA_FONT
    cell.number_format = fmt
    cell.border = THIN
    cell.alignment = Alignment(horizontal="right")


def _input(sheet, coordinate: str, value, fmt: str) -> None:
    cell = sheet[coordinate]
    cell.value = value
    cell.font = INPUT_FONT
    cell.fill = INPUT_FILL
    cell.number_format = fmt
    cell.border = THIN


def _scale(currency: str | None, unit: str) -> tuple[float, str]:
    choice = (unit or "auto").lower()
    if choice == "absolute":
        return 1.0, "absolute currency units"
    if choice == "billion":
        return 1_000_000_000.0, "billions"
    if choice == "crore" or (choice == "auto" and (currency or "").upper() == "INR"):
        return 10_000_000.0, "crore"
    return 1_000_000.0, "millions"


def _div(value, scale: float):
    if value is None:
        return None
    return float(value) / scale


def _scale_list(values, scale: float):
    if not isinstance(values, list):
        return values
    return [_div(item, scale) if item is not None else None for item in values]


def _first(values):
    if isinstance(values, list):
        return values[0] if values else None
    return values
