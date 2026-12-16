"""Turn row-oriented provider payloads into statement frames."""

from __future__ import annotations

import pandas as pd

DROP_COLUMNS = {
    "symbol",
    "reportedCurrency",
    "cik",
    "fillingDate",
    "acceptedDate",
    "calendarYear",
    "period",
    "link",
    "finalLink",
    "fiscalDateEnding",
}


def records_to_frame(records: list[dict] | None, date_field: str) -> pd.DataFrame:
    if not isinstance(records, list) or not records or not isinstance(records[0], dict):
        return pd.DataFrame()
    frame = pd.DataFrame(records)
    if date_field not in frame.columns:
        return pd.DataFrame()
    keep = [column for column in frame.columns if column == date_field or column not in DROP_COLUMNS]
    frame = frame[keep]
    frame[date_field] = frame[date_field].astype(str).str.slice(0, 10)
    frame = frame.set_index(date_field).T
    frame.columns = [str(column)[:10] for column in frame.columns]
    return frame
