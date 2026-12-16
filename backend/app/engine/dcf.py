"""Discounted cash flow valuation.

The explicit forecast and the terminal value are discounted separately.
If WACC does not exceed the Gordon growth rate, no terminal value is produced.
"""

from __future__ import annotations

from typing import Any

from app.engine.formulas import FORMULAS
from app.engine.mathutil import num


def discount_cash_flows(
    fcff: list[float],
    wacc: float,
    terminal_method: str,
    terminal_growth: float | None,
    exit_multiple: float | None,
    exit_metric: str,
    terminal_ebitda: float | None,
    terminal_ebit: float | None,
    net_debt: float | None,
    shares: float | None,
    current_price: float | None,
    mid_year: bool = False,
    ebitda_path: list[float] | None = None,
) -> dict[str, Any]:
    notes: list[str] = []
    wacc_value = num(wacc)
    if wacc_value is None or wacc_value <= 0:
        return _blocked("WACC must be a positive number before cash flows can be discounted.", notes)
    if not fcff:
        return _blocked("There are no forecast unlevered free cash flows to discount.", notes)
    if any(value is None for value in fcff):
        return _blocked("One or more forecast FCFF years is unavailable.", notes)

    method = terminal_method if terminal_method in {"gordon", "exit_multiple"} else "gordon"
    growth = num(terminal_growth)
    multiple = num(exit_multiple)
    terminal_value = None
    terminal_formula = None
    terminal_inputs: dict[str, Any] = {}

    if method == "gordon":
        if growth is None:
            return _blocked("Terminal growth is required for the Gordon growth method.", notes)
        if wacc_value <= growth:
            return _blocked(
                "Gordon growth is undefined because WACC does not exceed the terminal growth rate. No share price was calculated.",
                notes,
            )
        terminal_value = fcff[-1] * (1 + growth) / (wacc_value - growth)
        terminal_formula = FORMULAS["gordon_growth"]
        terminal_inputs = {"fcff_final": fcff[-1], "growth": growth, "wacc": wacc_value}
    else:
        base_metric = num(terminal_ebitda) if exit_metric != "ebit" else num(terminal_ebit)
        metric_name = "ebitda" if exit_metric != "ebit" else "ebit"
        if multiple is None:
            return _blocked("An exit multiple is required for the exit-multiple method.", notes)
        if base_metric is None:
            return _blocked(f"Terminal {metric_name.upper()} is unavailable, so the exit multiple cannot be applied.", notes)
        if base_metric <= 0:
            return _blocked(f"Terminal {metric_name.upper()} is not positive, so the exit multiple was not applied.", notes)
        terminal_value = base_metric * multiple
        terminal_formula = FORMULAS["exit_multiple"]
        terminal_inputs = {metric_name: base_metric, "exit_multiple": multiple}

    rows = []
    pv_explicit = 0.0
    for year_number, cash_flow in enumerate(fcff, start=1):
        exponent = year_number - 0.5 if mid_year else float(year_number)
        factor = 1 / (1 + wacc_value) ** exponent
        present = cash_flow * factor
        pv_explicit += present
        rows.append(
            {
                "year_index": year_number,
                "fcff": cash_flow,
                "ebitda": None if not ebitda_path or year_number - 1 >= len(ebitda_path) else ebitda_path[year_number - 1],
                "discount_exponent": exponent,
                "discount_factor": factor,
                "present_value": present,
            }
        )

    tv_exponent = (len(fcff) - 0.5) if mid_year else float(len(fcff))
    tv_factor = 1 / (1 + wacc_value) ** tv_exponent
    pv_terminal = terminal_value * tv_factor
    enterprise_value = pv_explicit + pv_terminal

    if net_debt is None:
        return _blocked("Net debt is unavailable, so enterprise value cannot be bridged to equity.", notes, extra={
            "enterprise_value": enterprise_value,
            "pv_explicit_fcff": pv_explicit,
            "pv_terminal_value": pv_terminal,
        })

    equity_value = enterprise_value - net_debt
    share_count = num(shares)
    price = None if share_count is None or share_count <= 0 else equity_value / share_count
    spot = num(current_price)
    upside = None if price is None or spot is None or spot == 0 else price / spot - 1
    if share_count is None or share_count <= 0:
        notes.append("Share count is unavailable or not positive. Equity value is shown and implied price is not.")
    if mid_year:
        notes.append("Mid-year discounting is applied: year t is discounted for t − 0.5 periods.")
    else:
        notes.append("Cash flows are discounted with a year-end convention.")
    notes.append("Equity value equals enterprise value minus net debt. Net cash (negative net debt) increases equity value.")

    return {
        "status": "ok",
        "terminal_method": method,
        "terminal_value": terminal_value,
        "terminal_formula": terminal_formula,
        "terminal_inputs": terminal_inputs,
        "pv_explicit_fcff": pv_explicit,
        "pv_terminal_value": pv_terminal,
        "enterprise_value": enterprise_value,
        "net_debt": net_debt,
        "equity_value": equity_value,
        "shares": share_count,
        "implied_share_price": price,
        "current_share_price": spot,
        "upside": upside,
        "mid_year": mid_year,
        "wacc": wacc_value,
        "years": rows,
        "bridge": [
            {"label": "Present value of explicit FCFF", "value": pv_explicit, "kind": "derived"},
            {"label": "Present value of terminal value", "value": pv_terminal, "kind": "derived"},
            {"label": "Enterprise value", "value": enterprise_value, "kind": "derived"},
            {"label": "Less: net debt", "value": net_debt, "kind": "derived"},
            {"label": "Equity value", "value": equity_value, "kind": "derived"},
            {"label": "Share count", "value": share_count, "kind": "input"},
            {"label": "Implied share price", "value": price, "kind": "derived"},
        ],
        "formulas": {
            "fcff": FORMULAS["fcff"],
            "terminal": terminal_formula,
            "enterprise_value": FORMULAS["enterprise_value"],
            "equity_value": FORMULAS["equity_value"],
            "implied_share_price": FORMULAS["implied_share_price"],
            "upside": FORMULAS["upside"],
        },
        "notes": notes,
        "missing": [],
    }


def _blocked(message: str, notes: list[str], extra: dict | None = None) -> dict[str, Any]:
    payload = {
        "status": "blocked",
        "reason": message,
        "notes": notes + [message],
        "missing": [message],
        "years": [],
        "bridge": [],
        "enterprise_value": None,
        "equity_value": None,
        "implied_share_price": None,
        "upside": None,
        "terminal_value": None,
        "pv_explicit_fcff": None,
        "pv_terminal_value": None,
    }
    if extra:
        payload.update(extra)
        payload["status"] = "blocked"
        payload["implied_share_price"] = None
        payload["equity_value"] = None
    return payload
