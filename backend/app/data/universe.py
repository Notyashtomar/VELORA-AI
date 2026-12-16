"""Listed identifiers and peer starting points.

This module stores tickers and names only. It does not store financial results.
"""

from __future__ import annotations

UNIVERSE = [
    {"ticker": "RELIANCE.NS", "name": "Reliance Industries Limited", "exchange": "NSE", "country": "IN", "currency_hint": "INR"},
    {"ticker": "TCS.NS", "name": "Tata Consultancy Services Limited", "exchange": "NSE", "country": "IN", "currency_hint": "INR"},
    {"ticker": "INFY.NS", "name": "Infosys Limited", "exchange": "NSE", "country": "IN", "currency_hint": "INR"},
    {"ticker": "HDFCBANK.NS", "name": "HDFC Bank Limited", "exchange": "NSE", "country": "IN", "currency_hint": "INR"},
    {"ticker": "AAPL", "name": "Apple Inc.", "exchange": "NASDAQ", "country": "US", "currency_hint": "USD"},
    {"ticker": "MSFT", "name": "Microsoft Corporation", "exchange": "NASDAQ", "country": "US", "currency_hint": "USD"},
    {"ticker": "NVDA", "name": "NVIDIA Corporation", "exchange": "NASDAQ", "country": "US", "currency_hint": "USD"},
    {"ticker": "AMZN", "name": "Amazon.com, Inc.", "exchange": "NASDAQ", "country": "US", "currency_hint": "USD"},
]

PEER_SUGGESTIONS = {
    "RELIANCE.NS": ["ONGC.NS", "BPCL.NS", "IOC.NS"],
    "TCS.NS": ["INFY.NS", "WIPRO.NS", "HCLTECH.NS"],
    "INFY.NS": ["TCS.NS", "WIPRO.NS", "HCLTECH.NS"],
    "HDFCBANK.NS": ["ICICIBANK.NS", "SBIN.NS", "KOTAKBANK.NS"],
    "AAPL": ["MSFT", "GOOGL"],
    "MSFT": ["AAPL", "GOOGL", "ORCL"],
    "NVDA": ["AMD", "AVGO", "QCOM"],
    "AMZN": ["GOOGL", "WMT", "MSFT"],
}


def match_universe(query: str) -> list[dict]:
    needle = query.strip().lower()
    if not needle:
        return list(UNIVERSE)
    hits = []
    for company in UNIVERSE:
        haystack = f"{company['ticker']} {company['name']} {company['exchange']}".lower()
        if needle in haystack:
            hits.append(dict(company))
    return hits


def peer_suggestions(ticker: str) -> list[str]:
    return list(PEER_SUGGESTIONS.get(ticker.upper(), []))
