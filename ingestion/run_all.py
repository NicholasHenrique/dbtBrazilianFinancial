"""Run every ingestion script in sequence: BCB SGS, BCB Focus, then stock prices.

Equivalent to running each module individually:
    python -m ingestion.ingest_bcb_sgs
    python -m ingestion.ingest_bcb_focus
    python -m ingestion.ingest_stock_prices
"""
from ingestion import ingest_bcb_focus, ingest_bcb_sgs, ingest_stock_prices


def main() -> None:
    ingest_bcb_sgs.main()
    ingest_bcb_focus.main()
    ingest_stock_prices.main()


if __name__ == "__main__":
    main()
