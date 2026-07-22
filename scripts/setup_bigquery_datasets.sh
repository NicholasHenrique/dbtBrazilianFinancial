#!/usr/bin/env bash
# One-time helper to create the BigQuery datasets this project expects.
# Requires the gcloud CLI to be installed and authenticated.
#
# Usage:
#   GCP_PROJECT_ID=your-project-id ./scripts/setup_bigquery_datasets.sh
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before running this script}"
LOCATION="${BQ_LOCATION:-US}"

for dataset in raw staging intermediate marts snapshots dbt_dev; do
    echo "Creating dataset ${PROJECT_ID}:${dataset} (location=${LOCATION})..."
    bq mk --location="${LOCATION}" --dataset "${PROJECT_ID}:${dataset}"
done