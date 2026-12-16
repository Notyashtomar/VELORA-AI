"""Sensitivity matrices.

WACC versus terminal growth discounts the base FCFF path. Operating-driver
matrices rebuild the forecast for each pair. Cells that fail a valuation
constraint stay blank and carry the reason.
"""

from __future__ import annotations

from typing import Any, Callable

from app.engine.dcf import discount_cash_flows
from app.engine.mathutil import num


WACC_AXIS = [0.08, 0.09, 0.10, 0.11, 0.12]
GROWTH_AXIS = [0.02, 0.025, 0.03, 0.035, 0.04]
EXIT_AXIS = [8.0, 10.0, 12.0, 14.0, 16.0]


def wacc_growth_matrix(
    fcff: list[float],
    net_debt: float | None,
    shares: float | None,
    current_price: float | None,
    ebitda_path: list[float] | None = None,
    wacc_axis: list[float] | None = None,
    growth_axis: list[float] | None = None,
    mid_year: bool = False,
    base_wacc: float | None = None,
    base_growth: float | None = None,
) -> dict[str, Any]:
    wacc_values = wacc_axis or WACC_AXIS
    growth_values = growth_axis or GROWTH_AXIS
    rows = []
    for wacc in wacc_values:
        cells = []
        for growth in growth_values:
            result = discount_cash_flows(
                fcff=fcff,
                wacc=wacc,
                terminal_method="gordon",
                terminal_growth=growth,
                exit_multiple=None,
                exit_metric="ebitda",
                terminal_ebitda=None,
                terminal_ebit=None,
                net_debt=net_debt,
                shares=shares,
                current_price=current_price,
                mid_year=mid_year,
                ebitda_path=ebitda_path,
            )
            cells.append(_cell(result, base_wacc, base_growth, wacc, growth))
        rows.append({"wacc": wacc, "cells": cells})
    return {
        "kind": "wacc_vs_terminal_growth",
        "wacc_axis": wacc_values,
        "column_axis": growth_values,
        "column_label": "Terminal growth",
        "rows": rows,
        "note": "Explicit FCFF is held at the base forecast. Only the discount rate and terminal growth change.",
    }


def exit_multiple_matrix(
    fcff: list[float],
    terminal_ebitda: float | None,
    terminal_ebit: float | None,
    exit_metric: str,
    net_debt: float | None,
    shares: float | None,
    current_price: float | None,
    wacc_axis: list[float] | None = None,
    multiple_axis: list[float] | None = None,
    mid_year: bool = False,
) -> dict[str, Any]:
    wacc_values = wacc_axis or WACC_AXIS
    multiples = multiple_axis or EXIT_AXIS
    rows = []
    for wacc in wacc_values:
        cells = []
        for multiple in multiples:
            result = discount_cash_flows(
                fcff=fcff,
                wacc=wacc,
                terminal_method="exit_multiple",
                terminal_growth=None,
                exit_multiple=multiple,
                exit_metric=exit_metric,
                terminal_ebitda=terminal_ebitda,
                terminal_ebit=terminal_ebit,
                net_debt=net_debt,
                shares=shares,
                current_price=current_price,
                mid_year=mid_year,
            )
            cells.append(_cell(result))
        rows.append({"wacc": wacc, "cells": cells})
    return {
        "kind": "wacc_vs_exit_multiple",
        "wacc_axis": wacc_values,
        "column_axis": multiples,
        "column_label": f"Exit {exit_metric.upper()} multiple",
        "rows": rows,
        "note": "Explicit FCFF and the terminal profit metric are held at the base forecast.",
    }


def driver_matrix(
    assumptions: dict,
    row_key: str,
    column_key: str,
    row_axis: list[float],
    column_axis: list[float],
    runner: Callable[[dict], dict],
    column_label: str,
) -> dict[str, Any]:
    rows = []
    for row_value in row_axis:
        cells = []
        for column_value in column_axis:
            case = dict(assumptions)
            case[row_key] = _broadcast(assumptions.get(row_key), row_value)
            case[column_key] = _broadcast(assumptions.get(column_key), column_value)
            if row_key == "wacc_override":
                case["wacc_override"] = row_value
            if column_key == "wacc_override":
                case["wacc_override"] = column_value
            result = runner(case)
            cells.append(_from_runner(result))
        rows.append({"value": row_value, "cells": cells})
    return {
        "kind": f"{row_key}_vs_{column_key}",
        "row_key": row_key,
        "column_key": column_key,
        "wacc_axis": row_axis,
        "column_axis": column_axis,
        "column_label": column_label,
        "rows": rows,
        "note": "Each cell rebuilds the forecast from the displayed operating assumptions and then values it.",
    }


def margins_around(base: float | None, spreads: list[float] | None = None) -> list[float]:
    if base is None:
        return []
    steps = spreads if spreads is not None else [-0.04, -0.02, 0.0, 0.02, 0.04]
    return [base + step for step in steps]


def _broadcast(existing: Any, value: float) -> list[float]:
    length = len(existing) if isinstance(existing, list) and existing else 5
    return [value] * length


def _cell(
    result: dict,
    base_wacc: float | None = None,
    base_growth: float | None = None,
    wacc: float | None = None,
    growth: float | None = None,
) -> dict[str, Any]:
    is_base = (
        base_wacc is not None
        and base_growth is not None
        and wacc is not None
        and growth is not None
        and abs(wacc - base_wacc) < 1e-9
        and abs(growth - base_growth) < 1e-9
    )
    if result.get("status") != "ok":
        return {
            "status": "blocked",
            "reason": result.get("reason"),
            "equity_value": None,
            "share_price": None,
            "upside": None,
            "is_base": is_base,
        }
    return {
        "status": "ok",
        "equity_value": result.get("equity_value"),
        "share_price": result.get("implied_share_price"),
        "upside": result.get("upside"),
        "enterprise_value": result.get("enterprise_value"),
        "is_base": is_base,
    }


def _from_runner(result: dict) -> dict[str, Any]:
    dcf = result.get("dcf") or {}
    if result.get("status") != "ok" or dcf.get("status") != "ok":
        return {
            "status": "blocked",
            "reason": (dcf.get("reason") if dcf else None) or "; ".join(result.get("missing") or []) or "Forecast or valuation is unavailable for this cell.",
            "equity_value": None,
            "share_price": None,
            "upside": None,
        }
    return {
        "status": "ok",
        "equity_value": dcf.get("equity_value"),
        "share_price": dcf.get("implied_share_price"),
        "upside": dcf.get("upside"),
        "enterprise_value": dcf.get("enterprise_value"),
    }


def nearest(value: float | None, axis: list[float]) -> float | None:
    if value is None or not axis:
        return None
    return min(axis, key=lambda item: abs(item - value))
