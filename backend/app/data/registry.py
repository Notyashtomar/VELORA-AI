"""Select a statement provider without binding the rest of the app to it."""

from __future__ import annotations

from app.data.alphavantage_provider import AlphaVantageProvider
from app.data.errors import DataUnavailable
from app.data.fmp_provider import FMPProvider
from app.data.yfinance_provider import YFinanceProvider


class FallbackProvider:
    def __init__(self, primary, fallback):
        self.primary = primary
        self.fallback = fallback
        self.name = primary.name
        self.capabilities = getattr(primary, "capabilities", {})

    def search(self, query: str) -> list[dict]:
        hits = []
        for provider in (self.primary, self.fallback):
            try:
                hits.extend(provider.search(query))
            except Exception:
                continue
        return _dedupe(hits)

    def profile(self, ticker: str) -> dict:
        return self._call("profile", ticker)

    def statements(self, ticker: str, period_type: str = "annual") -> dict:
        return self._call("statements", ticker, period_type)

    def prices(self, ticker: str) -> dict:
        return self._call("prices", ticker)

    def risk_free_rate(self, country: str | None):
        for provider in (self.primary, self.fallback):
            method = getattr(provider, "risk_free_rate", None)
            if method is None:
                continue
            try:
                quote = method(country)
            except Exception:
                continue
            if quote:
                return quote
        return None

    def segments(self, ticker: str) -> dict:
        method = getattr(self.primary, "segments", None)
        if method is None:
            return {"available": False, "reason": "The active provider has no segment-revenue endpoint.", "items": []}
        try:
            return method(ticker)
        except DataUnavailable as exc:
            return {"available": False, "reason": exc.message, "items": []}
        except Exception as exc:
            return {"available": False, "reason": str(exc), "items": []}

    def _call(self, method: str, ticker: str, *args):
        try:
            return getattr(self.primary, method)(ticker, *args)
        except Exception as primary_error:
            try:
                result = getattr(self.fallback, method)(ticker, *args)
            except Exception:
                if isinstance(primary_error, DataUnavailable):
                    raise primary_error
                raise DataUnavailable(self.primary.name, ticker, str(primary_error)) from primary_error
            note = f"Primary provider {self.primary.name} did not return this dataset ({primary_error}). Figures are from {self.fallback.name}."
            if isinstance(result, dict):
                result["fallback_from"] = self.primary.name
                result.setdefault("notes", []).append(note)
            return result


def build_provider(settings):
    yahoo = YFinanceProvider()
    choice = (settings.data_provider or "auto").lower()
    if choice == "yfinance":
        return yahoo
    if choice == "fmp":
        return FallbackProvider(FMPProvider(settings.fmp_api_key, settings.fmp_base_url), yahoo)
    if choice in {"alphavantage", "alpha_vantage"}:
        return FallbackProvider(AlphaVantageProvider(settings.alphavantage_api_key), yahoo)
    if settings.fmp_api_key:
        return FallbackProvider(FMPProvider(settings.fmp_api_key, settings.fmp_base_url), yahoo)
    if settings.alphavantage_api_key:
        return FallbackProvider(AlphaVantageProvider(settings.alphavantage_api_key), yahoo)
    return yahoo


def _dedupe(hits: list[dict]) -> list[dict]:
    seen = set()
    unique = []
    for hit in hits:
        ticker = (hit.get("ticker") or "").upper()
        if not ticker or ticker in seen:
            continue
        seen.add(ticker)
        unique.append(hit)
    return unique[:12]
