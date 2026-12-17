"""Yahoo Finance reads that do not use the yfinance session.

The yfinance quote session is being rate-limited. The chart and fundamentals
timeseries endpoints still return reported figures, so retrieval uses those.
"""

from __future__ import annotations

from datetime import datetime, timezone

import httpx
import pandas as pd

from app.data.errors import DataUnavailable

HEADERS = {"User-Agent": "Mozilla/5.0"}
TIMEOUT = 25

INCOME_KEYS = [
    "TotalRevenue",
    "OperatingRevenue",
    "CostOfRevenue",
    "ReconciledCostOfRevenue",
    "GrossProfit",
    "OperatingExpense",
    "NormalizedEBITDA",
    "EBITDA",
    "ReconciledDepreciation",
    "DepreciationAndAmortizationInIncomeStatement",
    "EBIT",
    "OperatingIncome",
    "InterestExpense",
    "PretaxIncome",
    "TaxProvision",
    "NetIncome",
    "NetIncomeCommonStockholders",
    "DilutedEPS",
    "BasicEPS",
    "DilutedAverageShares",
]
BALANCE_KEYS = [
    "CashAndCashEquivalents",
    "AccountsReceivable",
    "Inventory",
    "CurrentAssets",
    "NetPPE",
    "TotalAssets",
    "AccountsPayable",
    "CurrentLiabilities",
    "CurrentDebt",
    "LongTermDebt",
    "TotalDebt",
    "TotalLiabilitiesNetMinorityInterest",
    "StockholdersEquity",
    "CommonStockEquity",
    "OrdinarySharesNumber",
]
CASH_KEYS = [
    "OperatingCashFlow",
    "CapitalExpenditure",
    "FreeCashFlow",
    "InvestingCashFlow",
    "FinancingCashFlow",
    "ChangesInCash",
    "DepreciationAndAmortization",
    "CashDividendsPaid",
]


def load_market_bundle(ticker: str, period_type: str = "annual") -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    symbol = ticker.upper().strip()
    chart = _chart(symbol, range_="5y", interval="1mo")
    meta = chart.get("meta") or {}
    if not meta.get("regularMarketPrice") and not meta.get("longName") and not meta.get("shortName"):
        raise DataUnavailable("yahoo", symbol, "Yahoo Finance did not return a quote for this ticker.")
    prefix = "quarterly" if period_type == "quarterly" else "annual"
    income = _fundamentals_frame(symbol, INCOME_KEYS, prefix)
    balance = _fundamentals_frame(symbol, BALANCE_KEYS, prefix)
    cash = _fundamentals_frame(symbol, CASH_KEYS, prefix)
    if income.empty and balance.empty and cash.empty:
        raise DataUnavailable("yahoo", symbol, "Yahoo Finance did not return financial statements for this ticker.")
    profile_bits = _search_profile(symbol)
    info = _info_from_chart(symbol, meta, balance, profile_bits)
    prices = _prices_from_chart(symbol, chart, info.get("currency"))
    return info, income, balance, cash, prices


def latest_close(symbol: str) -> float | None:
    chart = _chart(symbol, range_="10d", interval="1d")
    closes = _closes(chart)
    return closes[-1] if closes else None


def _chart(symbol: str, range_: str, interval: str) -> dict:
    response = httpx.get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        params={"range": range_, "interval": interval},
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    if response.status_code >= 400:
        raise DataUnavailable("yahoo", symbol, f"Yahoo Finance chart returned HTTP {response.status_code}.")
    result = ((response.json().get("chart") or {}).get("result") or [None])[0]
    if not isinstance(result, dict):
        raise DataUnavailable("yahoo", symbol, "Yahoo Finance chart did not include a quote.")
    return result


def _fundamentals_frame(symbol: str, keys: list[str], prefix: str) -> pd.DataFrame:
    now = int(datetime.now(timezone.utc).timestamp())
    response = httpx.get(
        f"https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{symbol}",
        params={
            "symbol": symbol,
            "type": ",".join(f"{prefix}{key}" for key in keys),
            "period1": 1451606400,
            "period2": now,
        },
        headers=HEADERS,
        timeout=TIMEOUT,
    )
    if response.status_code >= 400:
        return pd.DataFrame()
    payload = response.json()
    rows = ((payload.get("timeseries") or {}).get("result") or [])
    by_date: dict[str, dict[str, float]] = {}
    for item in rows:
        if not isinstance(item, dict):
            continue
        type_name = ((item.get("meta") or {}).get("type") or [None])[0]
        if not isinstance(type_name, str):
            continue
        field = type_name[len(prefix):] if type_name.startswith(prefix) else type_name
        series = item.get(type_name)
        if not isinstance(series, list):
            continue
        for point in series:
            if not isinstance(point, dict):
                continue
            period_end = str(point.get("asOfDate") or "")[:10]
            raw = ((point.get("reportedValue") or {}).get("raw"))
            if not period_end or raw is None:
                continue
            by_date.setdefault(period_end, {})[field] = float(raw)
    if not by_date:
        return pd.DataFrame()
    frame = pd.DataFrame(by_date)
    frame = frame.reindex(sorted(frame.columns), axis=1)
    return frame


def _search_profile(symbol: str) -> dict:
    try:
        response = httpx.get(
            "https://query1.finance.yahoo.com/v1/finance/search",
            params={"q": symbol, "quotesCount": 6, "newsCount": 0},
            headers=HEADERS,
            timeout=8,
        )
        response.raise_for_status()
        quotes = response.json().get("quotes") or []
    except Exception:
        return {}
    for quote in quotes:
        if str(quote.get("symbol") or "").upper() == symbol.upper():
            return quote
    return quotes[0] if quotes else {}


def _info_from_chart(symbol: str, meta: dict, balance: pd.DataFrame, search_quote: dict) -> dict:
    price = meta.get("regularMarketPrice")
    shares = _latest(balance, "OrdinarySharesNumber")
    market_cap = None
    market_cap_kind = "unavailable"
    if price is not None and shares:
        market_cap = float(price) * float(shares)
        market_cap_kind = "derived"
    debt = _latest(balance, "TotalDebt")
    cash = _latest(balance, "CashAndCashEquivalents")
    enterprise = None
    enterprise_kind = "unavailable"
    if market_cap is not None and debt is not None and cash is not None:
        enterprise = market_cap + debt - cash
        enterprise_kind = "derived"
    country = None
    upper = symbol.upper()
    if upper.endswith(".NS") or upper.endswith(".BO"):
        country = "India"
    elif str(meta.get("exchangeName") or "").upper() in {"NMS", "NYQ", "NGM", "NCM", "ASE", "PCX"}:
        country = "United States"
    return {
        "symbol": symbol,
        "longName": meta.get("longName") or search_quote.get("longname"),
        "shortName": meta.get("shortName") or search_quote.get("shortname") or symbol,
        "currency": meta.get("currency"),
        "financialCurrency": meta.get("currency"),
        "currentPrice": price,
        "regularMarketPrice": price,
        "previousClose": meta.get("chartPreviousClose"),
        "marketCap": market_cap,
        "sharesOutstanding": shares,
        "enterpriseValue": enterprise,
        "sector": search_quote.get("sectorDisp") or search_quote.get("sector"),
        "industry": search_quote.get("industryDisp") or search_quote.get("industry"),
        "fullExchangeName": meta.get("fullExchangeName"),
        "exchange": meta.get("exchangeName"),
        "country": country,
        "beta": None,
        "website": None,
        "longBusinessSummary": None,
        "logo_url": None,
        "lastFiscalYearEnd": _month_name(_latest_period_any(balance)),
        "_market_cap_kind": market_cap_kind,
        "_enterprise_kind": enterprise_kind,
        "_shares_kind": "reported" if shares else "unavailable",
    }


def _prices_from_chart(symbol: str, chart: dict, currency: str | None) -> dict:
    timestamps = chart.get("timestamp") or []
    closes = _closes(chart)
    dates = []
    values = []
    for stamp, close in zip(timestamps, closes):
        if close is None:
            continue
        dates.append(datetime.fromtimestamp(int(stamp), timezone.utc).date().isoformat())
        values.append(float(close))
    return {
        "ticker": symbol,
        "currency": currency,
        "source": "Yahoo Finance chart",
        "retrieved_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "dates": dates,
        "close": values,
        "demonstration": False,
    }


def _closes(chart: dict) -> list[float | None]:
    indicators = chart.get("indicators") or {}
    series = (indicators.get("adjclose") or indicators.get("quote") or [{}])[0]
    values = series.get("adjclose") or series.get("close") or []
    return list(values)


def _latest(frame: pd.DataFrame, field: str) -> float | None:
    if frame.empty or field not in frame.index:
        return None
    values = [value for value in frame.loc[field].tolist() if value is not None and not pd.isna(value)]
    return float(values[-1]) if values else None


def _month_name(period_end: str | None) -> str | None:
    if not period_end:
        return None
    try:
        return datetime.fromisoformat(period_end[:10]).strftime("%B")
    except ValueError:
        return period_end


def _latest_period_any(frame: pd.DataFrame) -> str | None:
    if frame.empty:
        return None
    columns = [str(column)[:10] for column in frame.columns]
    return columns[-1] if columns else None
