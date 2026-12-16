"""Retrieve, cache and normalise market data. DEMO never touches the network."""

from __future__ import annotations

import copy
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.data.demo import demo_prices, demo_profile, demo_statements
from app.data.edgar import filing_index
from app.data.errors import DataUnavailable
from app.data.fx import spot_quote, translate_profile, translate_statements
from app.data.registry import build_provider
from app.data.universe import peer_suggestions
from app.models import DataCache


class MarketDataService:
    def __init__(self, settings, session: Session | None = None):
        self.settings = settings
        self.session = session
        self.provider = build_provider(settings)

    def search(self, query: str) -> list[dict]:
        from app.data.universe import match_universe

        local = match_universe(query)
        for hit in local:
            hit["source"] = "valora universe"
        remote: list[dict] = []
        try:
            remote = self.provider.search(query)
        except Exception:
            remote = []
        seen = {item["ticker"].upper() for item in local}
        for hit in remote:
            ticker = hit.get("ticker", "").upper()
            if ticker and ticker not in seen:
                local.append(hit)
                seen.add(ticker)
        if query.strip().upper() == "DEMO":
            local.insert(0, {"ticker": "DEMO", "name": "Northwind Industrial (Demonstration)", "exchange": "DEMO", "source": "demonstration dataset"})
        return local[:12]

    def load(self, ticker: str, period_type: str = "annual", refresh: bool = False) -> dict:
        ticker = ticker.upper().strip()
        if ticker == "DEMO":
            profile = demo_profile()
            statements = demo_statements(period_type)
            prices = demo_prices()
            return {
                "profile": profile,
                "statements": statements,
                "prices": prices,
                "filings": {"available": False, "reason": "The demonstration company has no regulatory filings.", "filings": []},
                "segments": {"available": False, "reason": "The demonstration company has no segment disclosure.", "items": []},
                "risk_free": {
                    "rate": 0.04,
                    "source": "demonstration assumption",
                    "retrieved_at": profile["retrieved_at"],
                    "interpretation": "4.0% is an editable demonstration assumption. It is not a government yield.",
                    "provenance": "assumption_default",
                },
                "peer_suggestions": [],
            }

        if hasattr(self.provider, "bundle"):
            cached = None if refresh else self._cache_get(f"bundle:{ticker}:{period_type}")
            if cached:
                profile, statements, prices = cached["profile"], cached["statements"], cached["prices"]
            else:
                profile, statements, prices = self.provider.bundle(ticker, period_type)
                self._cache_set(
                    f"bundle:{ticker}:{period_type}",
                    {"profile": profile, "statements": statements, "prices": prices},
                    self.settings.statement_cache_ttl_seconds,
                    statements.get("provider") or "bundle",
                )
        else:
            profile = self._cached("profile", ticker, "annual", self.settings.quote_cache_ttl_seconds, refresh, lambda: self.provider.profile(ticker))
            statements = self._cached(
                "statements",
                ticker,
                period_type,
                self.settings.statement_cache_ttl_seconds,
                refresh,
                lambda: self.provider.statements(ticker, period_type),
            )
            try:
                prices = self._cached("prices", ticker, "5y", self.settings.quote_cache_ttl_seconds, refresh, lambda: self.provider.prices(ticker))
            except DataUnavailable as exc:
                prices = {"ticker": ticker, "dates": [], "close": [], "error": exc.message, "source": exc.provider, "demonstration": False}
        filing_key = f"filings:{ticker}"
        filings = None if refresh else self._cache_get(filing_key)
        if filings is None:
            filings = filing_index(ticker, self.settings.sec_user_agent)
            self._cache_set(filing_key, filings, self.settings.statement_cache_ttl_seconds, "edgar")
        try:
            segments = self.provider.segments(ticker) if hasattr(self.provider, "segments") else {
                "available": False,
                "reason": "Segment revenue is not available from the active provider.",
                "items": [],
            }
        except Exception as exc:
            segments = {"available": False, "reason": str(exc), "items": []}
        country = profile.get("country")
        if ticker.endswith(".NS") or ticker.endswith(".BO"):
            country = "India"
        risk_key = f"riskfree:{(country or 'US').upper()}"
        risk_free = None if refresh else self._cache_get(risk_key)
        if risk_free is None:
            method = getattr(self.provider, "risk_free_rate", None)
            try:
                risk_free = method(country) if method else None
            except Exception:
                risk_free = None
            self._cache_set(risk_key, risk_free or {"rate": None}, self.settings.quote_cache_ttl_seconds, "yield")
        return {
            "profile": profile,
            "statements": statements,
            "prices": prices,
            "filings": filings,
            "segments": segments,
            "risk_free": risk_free,
            "peer_suggestions": peer_suggestions(ticker),
        }

    def _cached(self, kind: str, ticker: str, variant: str, ttl: int, refresh: bool, loader):
        key = f"{kind}:{ticker}:{variant}"
        if not refresh:
            cached = self._cache_get(key)
            if cached is not None:
                payload = copy.deepcopy(cached)
                payload["cache"] = "hit"
                return payload
        payload = loader()
        payload["cache"] = "miss"
        self._cache_set(key, payload, ttl, payload.get("provider") or payload.get("source") or kind)
        return payload

    def _cache_get(self, key: str):
        if self.session is None:
            return None
        row = self.session.get(DataCache, key)
        if row is None:
            return None
        retrieved = row.retrieved_at
        if retrieved.tzinfo is None:
            retrieved = retrieved.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - retrieved).total_seconds()
        if age > row.ttl_seconds:
            return None
        return row.payload_json

    def _cache_set(self, key: str, payload: dict, ttl: int, source: str) -> None:
        if self.session is None:
            return
        stored = copy.deepcopy(payload)
        stored.pop("cache", None)
        existing = self.session.get(DataCache, key)
        if existing is None:
            self.session.add(
                DataCache(cache_key=key, payload_json=stored, source=str(source)[:64], ttl_seconds=ttl, retrieved_at=datetime.now(timezone.utc))
            )
        else:
            existing.payload_json = stored
            existing.source = str(source)[:64]
            existing.ttl_seconds = ttl
            existing.retrieved_at = datetime.now(timezone.utc)
        self.session.commit()
