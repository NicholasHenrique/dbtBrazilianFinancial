"""Incrementally ingest daily stock closing prices from Yahoo Finance into BigQuery."""

from datetime import date, datetime, timedelta
import pandas as pd
import yfinance as yf
from ingestion.bigquery_client import get_bigquery_client, get_last_loaded_date, load_dataframe
from ingestion.config import BACKFILL_START_DATE, STOCK_TICKERS

RAW_TABLE = "stock_prices"

def fetch_prices(ticker: str, start_date: date):
    """Fetch daily closing prices for a ticker from start_date through today."""
    end_date = date.today() + timedelta(days=1)
    history = yf.download(ticker, start=start_date, end=end_date, progress=False)
    if history.empty:
        return history

    # Recent yfinance versions return MultiIndex columns (e.g. ("Close", ticker))
    # even for a single ticker; flatten them so column names are plain strings.
    if isinstance(history.columns, pd.MultiIndex):
        history.columns = history.columns.get_level_values(0)

    df = history.reset_index()[["Date", "Close"]].rename(
        columns={"Date": "reference_date", "Close": "close_price"}
    )
    df["reference_date"] = df["reference_date"].dt.date
    df["ticker"] = ticker
    return df[["reference_date", "ticker", "close_price"]]

def ingest_ticker(client, ticker: str) -> None:
    """Fetch and append any new rows for a single ticker."""
    last_date = get_last_loaded_date(
        client, RAW_TABLE, where_clause=f"ticker = '{ticker}'"
    )
    start_date = (
        last_date + timedelta(days=1)
        if last_date
        else datetime.strptime(BACKFILL_START_DATE, "%Y-%m-%d").date()
    )

    if start_date > date.today():
        print(f"{ticker}: already up to date.")
        return

    df = fetch_prices(ticker, start_date)
    if df.empty:
        print(f"{ticker}: no new data since {start_date}.")
        return

    load_dataframe(client, df, RAW_TABLE, key_columns=["ticker", "reference_date"])
    print(f"{ticker}: loaded {len(df)} new row(s) starting {start_date}.")

def main() -> None:
    client = get_bigquery_client()
    for ticker in STOCK_TICKERS:
        ingest_ticker(client, ticker)

if __name__ == "__main__":
    main()