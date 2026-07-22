"""Incrementally ingest Brazilian Central Bank (BCB) SGS time series into BigQuery.

For each configured series, this script looks up the most recent date already
loaded into its raw table and requests only the data published since then,
so a scheduled run only ever fetches what's new.
"""

from datetime import date, datetime, timedelta
import pandas as pd
import requests
from ingestion.bigquery_client import get_bigquery_client, get_last_loaded_date, load_dataframe
from ingestion.config import BACKFILL_START_DATE, BCB_REQUEST_HEADERS, BCB_SGS_BASE_URL, SGS_SERIES

# The BCB SGS API rejects daily-periodicity queries spanning more than 10
# years, so a full backfill has to be split into windows this size or smaller.
MAX_WINDOW_DAYS = 3650

def fetch_sgs_series(series_code: int, start_date: date, end_date: date) -> pd.DataFrame:
    """Fetch a BCB SGS series between start_date and end_date (both inclusive)."""
    url = BCB_SGS_BASE_URL.format(code=series_code)
    params = {
        "formato": "json",
        "dataInicial": start_date.strftime("%d/%m/%Y"),
        "dataFinal": end_date.strftime("%d/%m/%Y"),
    }

    response = requests.get(url, params=params, headers=BCB_REQUEST_HEADERS, timeout=30)
    if response.status_code == 404:
        # The API returns 404 (instead of an empty 200 payload) when there's
        # no published value yet in the requested window, e.g. querying
        # "today" before today's rate has been released.
        return pd.DataFrame(columns=["reference_date", "value"])
    response.raise_for_status()
    payload = response.json()

    df = pd.DataFrame(payload)
    if df.empty:
        return df

    df["reference_date"] = pd.to_datetime(df["data"], format="%d/%m/%Y").dt.date
    df["value"] = df["valor"].astype(float)
    return df[["reference_date", "value"]]

def fetch_sgs_series_in_chunks(series_code: int, start_date: date) -> pd.DataFrame:
    """Fetch a full SGS series from start_date through today.

    Splits the request into <= 10-year windows to stay within the BCB API's
    query-window limit for daily series.
    """
    chunks = []
    window_start = start_date
    today = date.today()

    while window_start <= today:
        window_end = min(window_start + timedelta(days=MAX_WINDOW_DAYS - 1), today)
        chunk = fetch_sgs_series(series_code, window_start, window_end)
        if not chunk.empty:
            chunks.append(chunk)
        window_start = window_end + timedelta(days=1)

    if not chunks:
        return pd.DataFrame(columns=["reference_date", "value"])

    # For lower-frequency series (e.g. monthly), the BCB API can return the
    # period covering a window's start date even if that date isn't the
    # period's first day, causing it to also appear in the previous window.
    combined = pd.concat(chunks, ignore_index=True)
    return combined.drop_duplicates(subset="reference_date", ignore_index=True)

def ingest_series(table_name: str, series_code: int) -> None:
    """Fetch and append any new rows for a single SGS series."""
    client = get_bigquery_client()
    last_date = get_last_loaded_date(client, table_name)
    start_date = (
        last_date + timedelta(days=1)
        if last_date
        else datetime.strptime(BACKFILL_START_DATE, "%Y-%m-%d").date()
    )

    if start_date > date.today():
        print(f"{table_name}: already up to date.")
        return

    df = fetch_sgs_series_in_chunks(series_code, start_date)
    if df.empty:
        print(f"{table_name}: no new data since {start_date}.")
        return

    load_dataframe(client, df, table_name, key_columns=["reference_date"])
    print(f"{table_name}: loaded {len(df)} new row(s) starting {start_date}.")

def main() -> None:
    for table_name, series_code in SGS_SERIES.items():
        ingest_series(table_name, series_code)

if __name__ == "__main__":
    main()