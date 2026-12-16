"""Bull, base and bear cases.

Scenario presets are assumptions. They are applied on top of the base case
and remain visible. They are not reported results.
"""

from __future__ import annotations

from typing import Any, Callable

from app.engine.mathutil import num

DEFAULT_PRESETS = {
    "bear": {
        "label": "Bear",
        "revenue_growth_delta": -0.04,
        "ebitda_margin_delta": -0.03,
        "tax_rate_delta": 0.0,
        "capex_pct_delta": 0.005,
        "dso_delta": 5.0,
        "dio_delta": 3.0,
        "dpo_delta": -2.0,
        "wacc_delta": 0.01,
        "terminal_growth_delta": -0.005,
    },
    "base": {
        "label": "Base",
        "revenue_growth_delta": 0.0,
        "ebitda_margin_delta": 0.0,
        "tax_rate_delta": 0.0,
        "capex_pct_delta": 0.0,
        "dso_delta": 0.0,
        "dio_delta": 0.0,
        "dpo_delta": 0.0,
        "wacc_delta": 0.0,
        "terminal_growth_delta": 0.0,
    },
    "bull": {
        "label": "Bull",
        "revenue_growth_delta": 0.03,
        "ebitda_margin_delta": 0.02,
        "tax_rate_delta": 0.0,
        "capex_pct_delta": -0.005,
        "dso_delta": -3.0,
        "dio_delta": -2.0,
        "dpo_delta": 2.0,
        "wacc_delta": -0.005,
        "terminal_growth_delta": 0.005,
    },
}


def resolve_presets(overrides: dict | None) -> dict[str, dict]:
    merged = {name: dict(spec) for name, spec in DEFAULT_PRESETS.items()}
    for name, spec in (overrides or {}).items():
        if name not in merged or not isinstance(spec, dict):
            continue
        merged[name].update(spec)
    return merged


def apply_scenario(assumptions: dict, preset: dict) -> dict:
    scenario = dict(assumptions)
    scenario["revenue_growth"] = _shift(assumptions.get("revenue_growth"), preset.get("revenue_growth"), preset.get("revenue_growth_delta"))
    scenario["ebitda_margin"] = _shift(assumptions.get("ebitda_margin"), preset.get("ebitda_margin"), preset.get("ebitda_margin_delta"))
    scenario["tax_rate"] = _shift(assumptions.get("tax_rate"), preset.get("tax_rate"), preset.get("tax_rate_delta"))
    scenario["capex_pct_sales"] = _shift(assumptions.get("capex_pct_sales"), preset.get("capex_pct_sales"), preset.get("capex_pct_delta"))
    scenario["dso"] = _shift(assumptions.get("dso"), preset.get("dso"), preset.get("dso_delta"))
    scenario["dio"] = _shift(assumptions.get("dio"), preset.get("dio"), preset.get("dio_delta"))
    scenario["dpo"] = _shift(assumptions.get("dpo"), preset.get("dpo"), preset.get("dpo_delta"))
    if preset.get("terminal_growth") is not None:
        scenario["terminal_growth"] = num(preset.get("terminal_growth"))
    elif assumptions.get("terminal_growth") is not None and preset.get("terminal_growth_delta") is not None:
        scenario["terminal_growth"] = num(assumptions.get("terminal_growth")) + num(preset.get("terminal_growth_delta"))
    if preset.get("wacc") is not None:
        scenario["wacc_override"] = num(preset.get("wacc"))
    else:
        scenario["wacc_delta"] = num(preset.get("wacc_delta")) or 0.0
    scenario["scenario_preset"] = preset
    return scenario


def _shift(base: list | None, absolute: list | float | None, delta: float | None) -> list | None:
    if absolute is not None:
        if isinstance(absolute, list):
            return [num(item) for item in absolute]
        base_list = list(base or [])
        return [num(absolute) for _ in base_list] or [num(absolute)]
    if base is None:
        return None
    change = num(delta) or 0.0
    return [None if num(item) is None else num(item) + change for item in base]


def run_scenarios(
    assumptions: dict,
    presets: dict[str, dict],
    runner: Callable[[dict], dict],
) -> dict[str, Any]:
    cases = []
    for name in ("bear", "base", "bull"):
        preset = presets[name]
        case_assumptions = apply_scenario(assumptions, preset)
        result = runner(case_assumptions)
        cases.append(
            {
                "name": name,
                "label": preset.get("label") or name.title(),
                "preset": preset,
                "assumptions_used": {
                    "revenue_growth": case_assumptions.get("revenue_growth"),
                    "ebitda_margin": case_assumptions.get("ebitda_margin"),
                    "tax_rate": case_assumptions.get("tax_rate"),
                    "capex_pct_sales": case_assumptions.get("capex_pct_sales"),
                    "dso": case_assumptions.get("dso"),
                    "dio": case_assumptions.get("dio"),
                    "dpo": case_assumptions.get("dpo"),
                    "terminal_growth": case_assumptions.get("terminal_growth"),
                    "wacc_delta": case_assumptions.get("wacc_delta"),
                    "wacc_override": case_assumptions.get("wacc_override"),
                },
                "provenance": "scenario_assumption",
                "result": result,
            }
        )
    return {
        "cases": cases,
        "note": "Bear, base and bull cases are assumption sets. They are not reported outcomes. Review the drivers before relying on a case.",
    }
