# One-time helper to create the BigQuery datasets this project expects.
# Requires the gcloud CLI (which bundles bq) to be installed and authenticated.
#
# Usage:
#   $env:GCP_PROJECT_ID = "your-project-id"
#   .\scripts\setup_bigquery_datasets.ps1

if (-not $env:GCP_PROJECT_ID) {
    Write-Error "Set GCP_PROJECT_ID before running this script."
    exit 1
}

$Location = if ($env:BQ_LOCATION) { $env:BQ_LOCATION } else { "US" }

foreach ($dataset in "raw","staging","intermediate","marts","snapshots","dbt_dev") {
    Write-Host "Creating dataset $($env:GCP_PROJECT_ID):$dataset (location=$Location)..."
    bq mk --location=$Location --dataset "$($env:GCP_PROJECT_ID):$dataset"
}
