"""Alpha Vantage statements adapter. Requires ALPHAVANTAGE_API_KEY."""

from __future__ import annotations

from typing import Any

import httpx

from app.data.canonical import classify_company, frames_to_statements, utc_now
from app.data.errors import DataUnavailable
from app.data.tabular import records_to_frame


class AlphaVantageProvider:
    name = "alphavantage"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self.capabilities = {"statements": True, "prices": False, "standalone": False, "segments": False, "filings": False}

    def search(self, query: str) -> list[dict[str, Any]]:
        payload = self._get({"function": "SYMBOL_SEARCH", "keywords": query})
        matches = payload.get("bestMatches") if isinstance(payload, dict) else None
        hits = []
        for item in matches or []:
            symbol = item.get("1. symbol")
            if symbol:
                hits.append(
                    {
                        "ticker": symbol,
                        "name": item.get("2. name") or symbol,
                        "exchange": item.get("4. region"),
                        "country": item.get("4. region"),
                        "currency_hint": item.get("8. currency"),
                        "source": self.name,
                    }
                )
        return hits

    def profile(self, ticker: str) -> dict[str, Any]:
        payload = self._get({"function": "OVERVIEW", "symbol": ticker})
        if not isinstance(payload, dict) or not payload.get("Symbol"):
            raise DataUnavailable(self.name, ticker, "No company overview was returned.")
        retrieved = utc_now()
        sector = payload.get("Sector")
        industry = payload.get("Industry")
        currency = payload.get("Currency")
        return {
            "ticker": ticker,
            "name": payload.get("Name") or ticker,
            "logo_url": None,
            "sector": sector,
            "industry": industry,
            "exchange": payload.get("Exchange"),
            "country": payload.get("Country"),
            "currency": currency,
            "market_cap": _float(payload.get("MarketCapitalization")),
            "share_price": None,
            "previous_close": None,
            "enterprise_value": None,
            "shares_outstanding": _float(payload.get("SharesOutstanding")),
            "beta": _float(payload.get("Beta")),
            "fiscal_year_end": payload.get("FiscalYearEnd"),
            "website": None,
            "description": payload.get("Description"),
            "company_type": classify_company(sector, industry),
            "demonstration": False,
            "retrieved_at": retrieved,
            "source": self.name,
            "provenance": {
                "market_cap": {"source": "Alpha Vantage OVERVIEW.MarketCapitalization", "retrieved_at": retrieved, "currency": currency, "kind": "vendor"},
                "beta": {"source": "Alpha Vantage OVERVIEW.Beta", "retrieved_at": retrieved, "currency": None, "kind": "vendor"},
                "share_price": {"source": "Alpha Vantage OVERVIEW", "retrieved_at": retrieved, "kind": "unavailable"},
            },
        }

    def statements(self, ticker: str, period_type: str = "annual") -> dict[str, Any]:
        key = "quarterlyReports" if period_type == "quarterly" else "annualReports"
        income = self._get({"function": "INCOME_STATEMENT", "symbol": ticker})
        balance = self._get({"function": "BALANCE_SHEET", "symbol": ticker})
        cash = self._get({"function": "CASH_FLOW", "symbol": ticker})
        profile = self.profile(ticker)
        income_rows = income.get(key) if isinstance(income, dict) else None
        if not income_rows:
            raise DataUnavailable(self.name, ticker, f"No {period_type} income statement was returned.")
        return frames_to_statements(
            records_to_frame(income_rows, "fiscalDateEnding"),
            records_to_frame((balance or {}).get(key) or [], "fiscalDateEnding"),
            records_to_frame((cash or {}).get(key) or [], "fiscalDateEnding"),
            ticker=ticker,
            provider=self.name,
            period_type=period_type,
            currency=profile.get("currency"),
            max_periods=12 if period_type == "quarterly" else 5,
            standalone_reason="Alpha Vantage standardised statements do not identify standalone Indian filings.",
        )

    def prices(self, ticker: str) -> dict[str, Any]:
        raise DataUnavailable(self.name, ticker, "Price history is not loaded from Alpha Vantage in this build. Use the market-data fallback.")

    def _get(self, params: dict) -> dict:
        if not self.api_key:
            raise DataUnavailable(self.name, params.get("symbol") or "", "ALPHAVANTAGE_API_KEY is not configured.")
        query = dict(params)
        query["apikey"] = self.api_key
        try:
            response = httpx.get("https://www.alphavantage.co/query", params=query, timeout=30)
        except httpx.HTTPError as exc:
            raise DataUnavailable(self.name, params.get("symbol") or "", str(exc)) from exc
        payload = response.json()
        if not isinstance(payload, dict):
            raise DataUnavailable(self.name, params.get("symbol") or "", "Unexpected response.")
        if payload.get("Note") or payload.get("Information") or payload.get("Error Message"):
            message = payload.get("Error Message") or payload.get("Note") or payload.get("Information")
            raise DataUnavailable(self.name, params.get("symbol") or "", str(message))
        return payload


def _float(value: Any) -> float | None:
    try:
        if value in (None, "", "None"):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None
