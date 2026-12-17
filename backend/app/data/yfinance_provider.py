"""Yahoo Finance adapter.

Figures are returned only when yfinance provides them. Empty frames become an
unavailable result rather than a filled statement. A rate limit is reported
as a rate limit, not as a missing company.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import yfinance as yf
from yfinance.exceptions import YFRateLimitError

from app.data.canonical import classify_company, frames_to_statements, utc_now
from app.data.errors import DataUnavailable
from app.data.universe import PEER_SUGGESTIONS
from app.data.yahoo_direct import latest_close, load_market_bundle

STANDALONE_REASON = (
    "The connected market-data provider returns consolidated, standardised statements. "
    "Standalone Indian statutory statements are not available from this provider."
)


class YFinanceProvider:
    name = "yfinance"

    def __init__(self) -> None:
        self.capabilities = {
            "statements": True,
            "prices": True,
            "standalone": False,
            "segments": False,
            "filings": False,
        }

    def search(self, query: str) -> list[dict[str, Any]]:
        # yfinance.Search goes through a session Yahoo is rate-limiting.
        # The public search endpoint still answers, so use that directly.
        try:
            import httpx

            response = httpx.get(
                "https://query1.finance.yahoo.com/v1/finance/search",
                params={"q": query, "quotesCount": 10, "newsCount": 0},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=8,
            )
            response.raise_for_status()
            quotes = response.json().get("quotes") or []
        except Exception:
            return []
        hits = []
        for quote in quotes:
            if not isinstance(quote, dict):
                continue
            if (quote.get("quoteType") or "").upper() != "EQUITY":
                continue
            symbol = quote.get("symbol")
            name = quote.get("shortname") or quote.get("longname") or symbol
            if not symbol or not name or "warrant" in str(name).lower():
                continue
            hits.append(
                {
                    "ticker": symbol,
                    "name": name,
                    "exchange": quote.get("exchDisp") or quote.get("exchange"),
                    "country": None,
                    "currency_hint": quote.get("currency") or quote.get("financialCurrency"),
                    "source": self.name,
                }
            )
        return hits

    def bundle(self, ticker: str, period_type: str = "annual") -> tuple[dict, dict, dict]:
        """Profile, statements and prices. Direct Yahoo endpoints are tried before yfinance."""
        try:
            return self._bundle_direct(ticker, period_type)
        except DataUnavailable:
            instrument = yf.Ticker(ticker)
            info = self._info_from(instrument, ticker)
            profile = self._profile_from_info(info, ticker)
            statements = self._statements_from(instrument, ticker, period_type, info)
            try:
                prices = self._prices_from(instrument, ticker)
            except DataUnavailable as exc:
                prices = {"ticker": ticker, "dates": [], "close": [], "error": exc.message, "source": self.name, "demonstration": False}
            return profile, statements, prices

    def _bundle_direct(self, ticker: str, period_type: str) -> tuple[dict, dict, dict]:
        info, income, balance, cash, prices = load_market_bundle(ticker, period_type)
        profile = self._profile_from_info(info, ticker)
        profile["source"] = "Yahoo Finance"
        for key, source, kind in (
            ("market_cap", "Yahoo Finance share price × reported ordinary shares", info.get("_market_cap_kind")),
            ("share_price", "Yahoo Finance chart regularMarketPrice", "vendor" if info.get("regularMarketPrice") is not None else "unavailable"),
            ("enterprise_value", "Market capitalisation + book debt − cash", info.get("_enterprise_kind")),
            ("shares_outstanding", "Yahoo Finance fundamentals OrdinarySharesNumber", info.get("_shares_kind")),
            ("beta", "Yahoo Finance", "unavailable"),
        ):
            profile["provenance"][key] = {
                "source": source,
                "retrieved_at": profile["retrieved_at"],
                "currency": profile.get("currency") if key not in {"beta", "shares_outstanding"} else None,
                "kind": kind or "unavailable",
            }
        statements = frames_to_statements(
            income,
            balance,
            cash,
            ticker=ticker.upper(),
            provider="Yahoo Finance",
            period_type=period_type,
            currency=info.get("financialCurrency") or info.get("currency"),
            max_periods=12 if period_type == "quarterly" else 5,
            standalone_reason=STANDALONE_REASON,
        )
        return profile, statements, prices

    def profile(self, ticker: str) -> dict[str, Any]:
        info = self._info(ticker)
        return self._profile_from_info(info, ticker)

    def _profile_from_info(self, info: dict, ticker: str) -> dict[str, Any]:
        currency = info.get("financialCurrency") or info.get("currency")
        sector = info.get("sector")
        industry = info.get("industry")
        retrieved = utc_now()
        price = _first(info, "currentPrice", "regularMarketPrice", "previousClose")
        market_cap = info.get("marketCap")
        shares = info.get("sharesOutstanding")
        enterprise = info.get("enterpriseValue")
        payload = {
            "ticker": ticker,
            "name": info.get("longName") or info.get("shortName") or ticker,
            "logo_url": info.get("logo_url"),
            "sector": sector,
            "industry": industry,
            "exchange": info.get("fullExchangeName") or info.get("exchange"),
            "country": info.get("country"),
            "currency": currency,
            "market_cap": market_cap,
            "share_price": price,
            "previous_close": info.get("previousClose"),
            "enterprise_value": enterprise,
            "shares_outstanding": shares,
            "beta": info.get("beta"),
            "fiscal_year_end": _fiscal_label(info.get("lastFiscalYearEnd")),
            "website": info.get("website"),
            "description": info.get("longBusinessSummary"),
            "company_type": classify_company(sector, industry),
            "demonstration": False,
            "retrieved_at": retrieved,
            "source": self.name,
            "provenance": {},
        }
        for key, source in (
            ("market_cap", "yfinance info.marketCap"),
            ("share_price", "yfinance info.currentPrice"),
            ("enterprise_value", "yfinance info.enterpriseValue"),
            ("shares_outstanding", "yfinance info.sharesOutstanding"),
            ("beta", "yfinance info.beta"),
        ):
            payload["provenance"][key] = {
                "source": source,
                "retrieved_at": retrieved,
                "currency": currency if key not in {"beta", "shares_outstanding"} else None,
                "kind": "vendor" if payload.get(key) is not None else "unavailable",
            }
        if not payload["name"]:
            raise DataUnavailable(self.name, ticker, "No company profile was returned.")
        return payload

    def statements(self, ticker: str, period_type: str = "annual") -> dict[str, Any]:
        instrument = yf.Ticker(ticker)
        return self._statements_from(instrument, ticker, period_type)

    def _statements_from(self, instrument: yf.Ticker, ticker: str, period_type: str, info: dict | None = None) -> dict[str, Any]:
        info = info if info is not None else self._info_from(instrument, ticker)
        currency = (info or {}).get("financialCurrency") or (info or {}).get("currency")
        if period_type == "quarterly":
            income = _frame(instrument, "quarterly_income_stmt", "quarterly_financials")
            balance = _frame(instrument, "quarterly_balance_sheet")
            cash = _frame(instrument, "quarterly_cashflow")
            limit = 12
        else:
            income = _frame(instrument, "income_stmt", "financials")
            balance = _frame(instrument, "balance_sheet")
            cash = _frame(instrument, "cashflow")
            limit = 5
        if _empty(income) and _empty(balance) and _empty(cash):
            raise DataUnavailable(
                self.name,
                ticker,
                f"No {period_type} financial statements were returned. If this persists, Yahoo Finance is likely rate-limiting the request. No figures were substituted.",
            )
        return frames_to_statements(
            income,
            balance,
            cash,
            ticker=ticker,
            provider=self.name,
            period_type=period_type,
            currency=currency,
            max_periods=limit,
            standalone_reason=STANDALONE_REASON,
        )

    def prices(self, ticker: str) -> dict[str, Any]:
        return self._prices_from(yf.Ticker(ticker), ticker)

    def _prices_from(self, instrument: yf.Ticker, ticker: str) -> dict[str, Any]:
        try:
            history = instrument.history(period="5y", auto_adjust=True)
        except Exception as exc:
            if _is_rate_limit(exc):
                raise DataUnavailable(self.name, ticker, "Yahoo Finance rate-limited the price request. Wait about a minute and refresh. No prices were substituted.") from exc
            raise DataUnavailable(self.name, ticker, f"Price history failed: {exc}") from exc
        if history is None or history.empty or "Close" not in history.columns:
            raise DataUnavailable(self.name, ticker, "No price history was returned.")
        monthly = history["Close"].resample("ME").last().dropna()
        info = _safe_info(instrument)
        return {
            "ticker": ticker,
            "currency": (info or {}).get("currency"),
            "source": "yfinance history",
            "retrieved_at": utc_now(),
            "dates": [index.date().isoformat() for index in monthly.index],
            "close": [float(value) for value in monthly.to_numpy()],
            "demonstration": False,
        }

    def risk_free_rate(self, country: str | None) -> dict[str, Any] | None:
        if (country or "").upper() in {"INDIA", "IN"}:
            return None
        quote = self._yield_quote("^TNX")
        if quote is None:
            return None
        raw = quote["raw"]
        if raw > 20:
            rate = raw / 10 / 100
            interpretation = "Yahoo ^TNX is quoted as ten times the percentage yield. The raw quote was divided by 1,000 to produce a decimal rate."
        elif raw > 1:
            rate = raw / 100
            interpretation = "The quote was above 1 and was treated as a percentage yield."
        else:
            rate = raw
            interpretation = "The quote was already a decimal yield."
        return {
            "rate": rate,
            "raw": raw,
            "symbol": "^TNX",
            "source": "yfinance ^TNX",
            "retrieved_at": utc_now(),
            "interpretation": interpretation,
            "currency_area": "USD",
        }

    def _yield_quote(self, symbol: str) -> dict[str, float] | None:
        try:
            raw = latest_close(symbol)
        except Exception:
            return None
        if raw is None:
            return None
        return {"raw": float(raw)}

    def _info(self, ticker: str) -> dict:
        return self._info_from(yf.Ticker(ticker), ticker)

    def _info_from(self, instrument: yf.Ticker, ticker: str) -> dict:
        try:
            info = instrument.info or {}
        except Exception as exc:
            if _is_rate_limit(exc):
                raise DataUnavailable(self.name, ticker, "Yahoo Finance rate-limited the profile request. Wait about a minute and refresh. No profile was substituted.") from exc
            raise DataUnavailable(self.name, ticker, f"Profile request failed: {exc}") from exc
        if not isinstance(info, dict) or not (info.get("longName") or info.get("shortName") or info.get("symbol")):
            raise DataUnavailable(
                self.name,
                ticker,
                "Yahoo Finance returned no profile. This is often a rate limit. Wait about a minute and refresh. No profile was substituted.",
            )
        return info


def _fiscal_label(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and value > 10_000:
        from datetime import datetime, timezone

        return datetime.fromtimestamp(value, timezone.utc).strftime("%B")
    return str(value)


def _is_rate_limit(exc: Exception) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    return isinstance(exc, YFRateLimitError) or "rate limit" in text or "too many requests" in text


def _safe_info(instrument: yf.Ticker) -> dict:
    try:
        info = instrument.info
    except Exception:
        return {}
    return info if isinstance(info, dict) else {}


def _frame(instrument: yf.Ticker, *names: str) -> pd.DataFrame | None:
    for name in names:
        frame = getattr(instrument, name, None)
        if isinstance(frame, pd.DataFrame) and not frame.empty:
            return frame
    return None


def _empty(frame: pd.DataFrame | None) -> bool:
    return frame is None or frame.empty


def _first(info: dict, *keys: str):
    for key in keys:
        value = info.get(key)
        if value is not None:
            return value
    return None


def suggested_peers(ticker: str) -> list[str]:
    return list(PEER_SUGGESTIONS.get(ticker.upper(), []))
