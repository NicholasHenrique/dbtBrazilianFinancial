"""Configuration constants shared by the ingestion scripts."""
import os

GCP_PROJECT_ID = os.environ["GCP_PROJECT_ID"]
RAW_DATASET = "raw"
BCB_SGS_BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
BCB_FOCUS_URL = (
    "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/"
    "ExpectativasMercadoAnuais"
)

# The BCB APIs sit behind a WAF that returns 406 Not Acceptable for the
# default "python-requests/x.x" User-Agent, so requests must impersonate a browser.
BCB_REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}
# BCB SGS series codes: https://www3.bcb.gov.br/sgspub
SGS_SERIES = {
    "selic_daily": 11,       # Daily Selic policy rate
    "cambio_ptax_daily": 1,  # Daily USD/BRL PTAX selling rate
    "ipca_monthly": 433,     # Monthly IPCA inflation rate
}
# Yahoo Finance tickers tracked by this project.
STOCK_TICKERS = ["PETR4.SA", "VALE3.SA", "ITUB4.SA", "^BVSP"]
# Earliest date to backfill when a raw table doesn't exist yet.
BACKFILL_START_DATE = "2015-01-01"