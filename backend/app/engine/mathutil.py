"""Small numeric helpers. Missing values stay missing."""

from __future__ import annotations

import math
from typing import Any


def num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def div(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def clamp_years(values: list[float | None] | None, horizon: int) -> list[float | None]:
    source = list(values or [])
    if not source:
        return [None] * horizon
    if len(source) >= horizon:
        return source[:horizon]
    filler = source[-1]
    return source + [filler] * (horizon - len(source))
