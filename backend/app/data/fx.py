"""Spot FX translation.

Every historical period is multiplied by the latest spot rate. The result is
labeled as a spot translation, not as constant-currency history.
"""

from __future__ import annotations

import copy
from typing import Any

import yfinance as yf

from app.data.canonical import utc_now

SHARE_COUNT_KEYS = {"ordinary_shares", "diluted_shares"}


def spot_quote(native: str | None, display: str | None) -> dict[str, Any] | None:
    if not native or not display or native.upper() == display.upper():
        return None
    direct = f"{native.upper()}{display.upper()}=X"
    rate = _last_close(direct)
    if rate is not None and rate > 0:
        pair = direct
        used = rate
        inverted = False
    else:
        inverse = f"{display.upper()}{native.upper()}=X"
        raw = _last_close(inverse)
        if raw is None or raw == 0:
            return None
        pair = inverse
        used = 1 / raw
        inverted = True
    return {
        "native": native.upper(),
        "display": display.upper(),
        "rate": used,
        "pair": pair,
        "inverted": inverted,
        "retrieved_at": utc_now(),
        "source": f"yfinance {pair}",
        "note": (
            "Every period is translated at this latest spot rate. "
            "This is not a constant-currency series and it is not a set of historical period-end rates."
        ),
    }


def translate_statements(statements: dict, quote: dict) -> dict:
    converted = copy.deepcopy(statements)
    rate = quote["rate"]
    for statement in converted.get("statements", {}).values():
        for key, line in statement.items():
            if key in SHARE_COUNT_KEYS:
                continue
            line["values"] = [None if value is None else float(value) * rate for value in line.get("values") or []]
            line["fx"] = "spot_translated"
    converted["currency"] = quote["display"]
    converted["native_currency"] = quote["native"]
    converted["fx"] = quote
    converted.setdefault("notes", []).append(quote["note"])
    return converted


def translate_profile(profile: dict, quote: dict) -> dict:
    converted = copy.deepcopy(profile)
    rate = quote["rate"]
    for key in ("market_cap", "share_price", "previous_close", "enterprise_value"):
        if converted.get(key) is not None:
            converted[key] = float(converted[key]) * rate
    converted["currency"] = quote["display"]
    converted["native_currency"] = quote["native"]
    converted["fx"] = quote
    return converted


def _last_close(symbol: str) -> float | None:
    try:
        history = yf.Ticker(symbol).history(period="10d")
    except Exception:
        return None
    if history is None or history.empty or "Close" not in history.columns:
        return None
    series = history["Close"].dropna()
    if series.empty:
        return None
    return float(series.iloc[-1])
