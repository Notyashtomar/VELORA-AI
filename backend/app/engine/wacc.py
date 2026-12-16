"""WACC and CAPM. Weights and component rates are explicit inputs."""

from __future__ import annotations

from typing import Any

from app.engine.formulas import FORMULAS
from app.engine.mathutil import num


def calculate_wacc(
    risk_free_rate: float | None,
    beta: float | None,
    equity_risk_premium: float | None,
    cost_of_debt: float | None,
    tax_rate: float | None,
    equity_value: float | None,
    debt_value: float | None,
    equity_weight: float | None = None,
    debt_weight: float | None = None,
    wacc_override: float | None = None,
    provenance: dict | None = None,
) -> dict[str, Any]:
    provenance = provenance or {}
    notes: list[str] = []
    missing: list[str] = []

    equity_value = num(equity_value)
    debt_value = num(debt_value)
    if debt_value is not None and debt_value < 0:
        notes.append("Book debt was negative and was not used. Debt value is unavailable until a non-negative value is supplied.")
        debt_value = None

    if equity_weight is None and debt_weight is None:
        if equity_value is None or debt_value is None:
            missing.extend(key for key, value in (("equity_value", equity_value), ("debt_value", debt_value)) if value is None)
            weight_source = "unavailable"
            equity_weight_value = None
            debt_weight_value = None
            total_capital = None
        else:
            total_capital = equity_value + debt_value
            if total_capital <= 0:
                missing.append("capital_structure")
                weight_source = "unavailable"
                equity_weight_value = None
                debt_weight_value = None
            else:
                equity_weight_value = equity_value / total_capital
                debt_weight_value = debt_value / total_capital
                weight_source = "market_equity_and_book_debt"
                notes.append(
                    "Debt weight uses the latest reported book debt as a proxy for the market value of debt. "
                    "Equity weight uses the current market capitalisation."
                )
    else:
        equity_weight_value = num(equity_weight)
        debt_weight_value = num(debt_weight)
        total_capital = None
        weight_source = "user"
        if equity_weight_value is None or debt_weight_value is None:
            missing.append("capital_structure_weights")
        elif abs((equity_weight_value + debt_weight_value) - 1) > 0.001:
            missing.append("capital_structure_weights")
            notes.append("Equity weight and debt weight must sum to 1.")

    risk_free = num(risk_free_rate)
    beta_value = num(beta)
    premium = num(equity_risk_premium)
    pre_tax_debt = num(cost_of_debt)
    tax = num(tax_rate)

    for key, value in (
        ("risk_free_rate", risk_free),
        ("beta", beta_value),
        ("equity_risk_premium", premium),
        ("cost_of_debt", pre_tax_debt),
        ("tax_rate", tax),
    ):
        if value is None:
            missing.append(key)

    cost_of_equity = None
    after_tax_debt = None
    if risk_free is not None and beta_value is not None and premium is not None:
        cost_of_equity = risk_free + beta_value * premium
    if pre_tax_debt is not None and tax is not None:
        after_tax_debt = pre_tax_debt * (1 - tax)

    override = num(wacc_override)
    weights_ok = (
        equity_weight_value is not None
        and debt_weight_value is not None
        and abs((equity_weight_value + debt_weight_value) - 1) <= 0.001
    )
    calculated = None
    if cost_of_equity is not None and after_tax_debt is not None and weights_ok:
        calculated = equity_weight_value * cost_of_equity + debt_weight_value * after_tax_debt

    if override is not None:
        wacc = override
        source = "user_override"
        notes.append("WACC is a user override. The CAPM build is shown for reference and is not the rate used in the valuation.")
        status = "ok"
    elif calculated is None:
        wacc = None
        source = "unavailable"
        status = "blocked"
    else:
        wacc = calculated
        source = "calculated"
        status = "ok"

    if wacc is not None and wacc <= 0:
        status = "blocked"
        notes.append("WACC must be positive to discount cash flows.")

    # de-duplicate missing while preserving order
    seen: set[str] = set()
    missing_unique = []
    for item in missing:
        if item not in seen:
            seen.add(item)
            missing_unique.append(item)

    return {
        "status": status,
        "wacc": wacc if status == "ok" else None,
        "calculated_wacc": calculated,
        "source": source,
        "cost_of_equity": cost_of_equity,
        "cost_of_debt_pretax": pre_tax_debt,
        "cost_of_debt_after_tax": after_tax_debt,
        "tax_rate": tax,
        "risk_free_rate": risk_free,
        "beta": beta_value,
        "equity_risk_premium": premium,
        "equity_value": equity_value,
        "debt_value": debt_value,
        "total_capital": total_capital,
        "equity_weight": equity_weight_value,
        "debt_weight": debt_weight_value,
        "weight_source": weight_source,
        "formulas": {
            "cost_of_equity": FORMULAS["cost_of_equity"],
            "after_tax_cost_of_debt": FORMULAS["after_tax_cost_of_debt"],
            "wacc": FORMULAS["wacc"],
        },
        "missing": missing_unique if status != "ok" and override is None else [],
        "notes": notes,
        "provenance": provenance,
    }
