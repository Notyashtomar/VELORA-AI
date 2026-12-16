"""SEC EDGAR filing index.

This adapter returns filing references for US issuers. It does not parse XBRL
into statement lines, because a partial tag map would risk presenting the wrong figure.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.data.canonical import utc_now

_TICKERS: dict[str, str] | None = None


def filing_index(ticker: str, user_agent: str) -> dict[str, Any]:
    if "." in ticker:
        return {
            "available": False,
            "reason": "SEC EDGAR covers US registrants. This ticker is not looked up as a US CIK.",
            "filings": [],
        }
    if not user_agent.strip():
        return {"available": False, "reason": "SEC_USER_AGENT is empty, so EDGAR was not called.", "filings": []}
    try:
        cik = _cik_for(ticker, user_agent)
    except Exception as exc:
        return {"available": False, "reason": f"EDGAR ticker lookup failed: {exc}", "filings": []}
    if not cik:
        return {"available": False, "reason": "No SEC CIK was found for this ticker.", "filings": []}
    headers = {"User-Agent": user_agent, "Accept": "application/json"}
    try:
        response = httpx.get(f"https://data.sec.gov/submissions/CIK{cik}.json", headers=headers, timeout=20)
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        return {"available": False, "reason": f"EDGAR submissions request failed: {exc}", "filings": []}
    recent = (payload.get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    dates = recent.get("filingDate") or []
    accessions = recent.get("accessionNumber") or []
    documents = recent.get("primaryDocument") or []
    filings = []
    for index, form in enumerate(forms):
        if form not in {"10-K", "10-Q", "20-F", "6-K"}:
            continue
        accession = str(accessions[index]).replace("-", "")
        document = documents[index] if index < len(documents) else ""
        filings.append(
            {
                "form": form,
                "filed": dates[index] if index < len(dates) else None,
                "accession": accessions[index] if index < len(accessions) else None,
                "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession}/{document}",
                "source": "SEC EDGAR submissions",
            }
        )
        if len(filings) >= 8:
            break
    return {
        "available": True,
        "cik": cik,
        "retrieved_at": utc_now(),
        "source": "SEC EDGAR submissions index",
        "filings": filings,
        "statement_numbers": "not_extracted",
        "reason": "Filing links are provided as source references. Statement figures on this platform are not parsed from XBRL in this build.",
    }


def _cik_for(ticker: str, user_agent: str) -> str | None:
    global _TICKERS
    if _TICKERS is None:
        response = httpx.get(
            "https://www.sec.gov/files/company_tickers.json",
            headers={"User-Agent": user_agent},
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
        _TICKERS = {str(item.get("ticker", "")).upper(): str(item.get("cik_str", "")).zfill(10) for item in payload.values()}
    return _TICKERS.get(ticker.upper())
