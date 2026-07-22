"""Shared helpers for reading from and writing to BigQuery raw tables."""

import os

from google.cloud import bigquery
from google.oauth2 import service_account
from ingestion.config import GCP_PROJECT_ID, RAW_DATASET

def get_bigquery_client() -> bigquery.Client:
    """Build a BigQuery client.

    Uses the service account keyfile pointed to by GCP_KEYFILE_PATH when set
    (local development, matching the dbt profile). In CI, the
    google-github-actions/auth step already configures Application Default
    Credentials, so no keyfile is needed there.
    """
    keyfile_path = os.environ.get("GCP_KEYFILE_PATH")
    if keyfile_path:
        credentials = service_account.Credentials.from_service_account_file(keyfile_path)
        return bigquery.Client(project=GCP_PROJECT_ID, credentials=credentials)
    return bigquery.Client(project=GCP_PROJECT_ID)

def get_last_loaded_date(
    client: bigquery.Client,
    table_name: str,
    date_column: str = "reference_date",
    where_clause: str | None = None,
):
    """Return the most recent date already loaded into a raw table.

    Returns None if the table doesn't exist yet, so callers can fall back to
    a full backfill.
    """
    table_id = f"{GCP_PROJECT_ID}.{RAW_DATASET}.{table_name}"
    query = f"SELECT MAX({date_column}) AS last_date FROM `{table_id}`"
    if where_clause:
        query += f" WHERE {where_clause}"

    try:
        rows = list(client.query(query).result())
    except Exception:
        return None

    return rows[0]["last_date"] if rows else None

def load_dataframe(client: bigquery.Client, df, table_name: str, key_columns: list[str] | None = None) -> None:
    """Append a dataframe to a raw BigQuery table, creating it on first load.

    If key_columns is given, rows whose key already exists in the target
    table are dropped first. This is what makes ingestion safe to run twice
    (e.g. a local run and a CI run close together, or a manual re-trigger) —
    without it, get_last_loaded_date's "fetch only what's new" check has a
    race: two runs can both compute the same last-loaded date and both
    append the same newly-published row.
    """
    table_id = f"{GCP_PROJECT_ID}.{RAW_DATASET}.{table_name}"

    if key_columns:
        df = _drop_already_loaded_rows(client, df, table_id, key_columns)
        if df.empty:
            return

    job_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        autodetect=True,
    )
    load_job = client.load_table_from_dataframe(df, table_id, job_config=job_config)
    load_job.result()

def _drop_already_loaded_rows(client: bigquery.Client, df, table_id: str, key_columns: list[str]):
    """Filter out rows of df whose key_columns already exist in table_id."""
    columns = ", ".join(key_columns)
    try:
        existing = client.query(f"SELECT {columns} FROM `{table_id}`").to_dataframe()
    except Exception:
        # Table doesn't exist yet (first load) — nothing to de-duplicate against.
        return df

    if existing.empty:
        return df

    merged = df.merge(existing.drop_duplicates(), on=key_columns, how="left", indicator=True)
    return df[merged["_merge"].to_numpy() == "left_only"].reset_index(drop=True)