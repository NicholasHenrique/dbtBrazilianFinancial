"""Ingest BCB Focus market expectations for annual IPCA forecasts into BigQuery.

Unlike the SGS series, this table is intentionally appended in full on every
run: each run captures the forecast distribution as published *today* for
each target year. A dbt snapshot on top of this data tracks how the median
forecast for a given year evolves as new market survey results come in.
"""

from datetime import date
from urllib.parse import quote, urlencode
import pandas as pd
import requests
from ingestion.bigquery_client import get_bigquery_client, load_dataframe
from ingestion.config import BCB_FOCUS_URL, BCB_REQUEST_HEADERS

def fetch_focus_ipca_expectations() -> pd.DataFrame:
    """Fetch the latest annual IPCA expectations from the BCB Focus survey."""
    params = {
        "$filter": "Indicador eq 'IPCA' and baseCalculo eq 0",
        "$format": "json",
        "$orderby": "Data desc",
        "$top": 100,
    }
    # This OData endpoint's parser breaks on "+"-encoded spaces (requests'
    # default), so the query string is built manually using %20 instead.
    query_string = urlencode(params, quote_via=quote)
    response = requests.get(
        f"{BCB_FOCUS_URL}?{query_string}", headers=BCB_REQUEST_HEADERS, timeout=30
    )
    response.raise_for_status()
    records = response.json()["value"]

    df = pd.DataFrame(records)
    if df.empty:
        return df

    df["forecast_date"] = pd.to_datetime(df["Data"]).dt.date
    df["target_year"] = df["DataReferencia"].astype(int)
    df["median_forecast"] = df["Mediana"].astype(float)
    df["ingested_at"] = date.today()

    return df[["forecast_date", "target_year", "median_forecast", "ingested_at"]]

def main() -> None:
    client = get_bigquery_client()
    df = fetch_focus_ipca_expectations()
    if df.empty:
        print("focus_ipca_expectations: no data returned by the API.")
        return

    load_dataframe(client, df, "focus_ipca_expectations")
    print(f"focus_ipca_expectations: loaded {len(df)} row(s) for {date.today()}.")

if __name__ == "__main__":
    main()