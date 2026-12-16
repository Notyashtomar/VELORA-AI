"""Financial Modeling Prep adapter.

The stable API is used. Without FMP_API_KEY the adapter is not selected.
A failed call is an error, not a fabricated statement.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.data.canonical import classify_company, frames_to_statements, utc_now
from app.data.errors import DataUnavailable
from app.data.tabular import records_to_frame

STANDALONE_REASON = (
    "Financial Modeling Prep standardised statements are treated as consolidated. "
    "Standalone statutory statements are not requested from this provider."
)


class FMPProvider:
    name = "fmp"

    def __init__(self, api_key: str, base_url: str) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.capabilities = {"statements": True, "prices": True, "standalone": False, "segments": True, "filings": False}

    def search(self, query: str) -> list[dict[str, Any]]:
        payload = self._get("/search-symbol", {"query": query, "limit": 8})
        if not isinstance(payload, list):
            return []
        hits = []
        for item in payload:
            symbol = item.get("symbol")
            if not symbol:
                continue
            hits.append(
                {
                    "ticker": symbol,
                    "name": item.get("name") or symbol,
                    "exchange": item.get("exchange"),
                    "country": None,
                    "currency_hint": item.get("currency"),
                    "source": self.name,
                }
            )
        return hits

    def profile(self, ticker: str) -> dict[str, Any]:
        payload = self._get("/profile", {"symbol": ticker})
        item = payload[0] if isinstance(payload, list) and payload else None
        if not isinstance(item, dict):
            raise DataUnavailable(self.name, ticker, "No company profile was returned.")
        retrieved = utc_now()
        currency = item.get("currency")
        sector = item.get("sector")
        industry = item.get("industry")
        return {
            "ticker": ticker,
            "name": item.get("companyName") or ticker,
            "logo_url": item.get("image"),
            "sector": sector,
            "industry": industry,
            "exchange": item.get("exchange"),
            "country": item.get("country"),
            "currency": currency,
            "market_cap": item.get("marketCap") or item.get("mktCap"),
            "share_price": item.get("price"),
            "previous_close": None,
            "enterprise_value": None,
            "shares_outstanding": item.get("sharesOutstanding") or None,
            "beta": item.get("beta"),
            "fiscal_year_end": None,
            "website": item.get("website"),
            "description": item.get("description"),
            "company_type": classify_company(sector, industry),
            "demonstration": False,
            "retrieved_at": retrieved,
            "source": self.name,
            "provenance": {
                key: {"source": f"FMP profile.{key}", "retrieved_at": retrieved, "currency": currency, "kind": "vendor"}
                for key in ("market_cap", "share_price", "beta")
            },
        }

    def statements(self, ticker: str, period_type: str = "annual") -> dict[str, Any]:
        period = "quarter" if period_type == "quarterly" else "annual"
        income = self._get("/income-statement", {"symbol": ticker, "period": period, "limit": 12 if period == "quarter" else 5})
        balance = self._get("/balance-sheet-statement", {"symbol": ticker, "period": period, "limit": 12 if period == "quarter" else 5})
        cash = self._get("/cash-flow-statement", {"symbol": ticker, "period": period, "limit": 12 if period == "quarter" else 5})
        profile = self.profile(ticker)
        if not isinstance(income, list) or not income:
            raise DataUnavailable(self.name, ticker, f"No {period_type} income statement was returned.")
        return frames_to_statements(
            records_to_frame(income, "date"),
            records_to_frame(balance if isinstance(balance, list) else [], "date"),
            records_to_frame(cash if isinstance(cash, list) else [], "date"),
            ticker=ticker,
            provider=self.name,
            period_type=period_type,
            currency=profile.get("currency"),
            max_periods=12 if period_type == "quarterly" else 5,
            standalone_reason=STANDALONE_REASON,
        )

    def prices(self, ticker: str) -> dict[str, Any]:
        payload = self._get("/historical-price-eod/light", {"symbol": ticker})
        rows = payload if isinstance(payload, list) else payload.get("historical") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or not rows:
            raise DataUnavailable(self.name, ticker, "No price history was returned.")
        rows = list(reversed(rows))[-60:]
        return {
            "ticker": ticker,
            "currency": None,
            "source": "FMP historical price",
            "retrieved_at": utc_now(),
            "dates": [str(row.get("date"))[:10] for row in rows],
            "close": [float(row["price"]) for row in rows if row.get("price") is not None],
            "demonstration": False,
        }

    def segments(self, ticker: str) -> dict[str, Any]:
        payload = self._get("/revenue-product-segmentation", {"symbol": ticker, "period": "annual"})
        if not isinstance(payload, list) or not payload:
            return {"available": False, "reason": "FMP did not return product revenue segmentation for this company.", "items": []}
        return {"available": True, "source": "FMP revenue-product-segmentation", "retrieved_at": utc_now(), "items": payload[:5]}

    def _get(self, path: str, params: dict) -> Any:
        if not self.api_key:
            raise DataUnavailable(self.name, params.get("symbol") or "", "FMP_API_KEY is not configured.")
        query = dict(params)
        query["apikey"] = self.api_key
        try:
            response = httpx.get(f"{self.base_url}{path}", params=query, timeout=30)
        except httpx.HTTPError as exc:
            raise DataUnavailable(self.name, params.get("symbol") or "", str(exc)) from exc
        if response.status_code >= 400:
            raise DataUnavailable(self.name, params.get("symbol") or "", f"HTTP {response.status_code}")
        payload = response.json()
        if isinstance(payload, dict) and payload.get("Error Message"):
            raise DataUnavailable(self.name, params.get("symbol") or "", str(payload.get("Error Message")))
        return payload
