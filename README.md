# Brazilian Financial Data Pipeline with dbt

A daily analytics pipeline that ingests Brazilian macroeconomic and stock
market data from public APIs into BigQuery, transforms it with dbt, and
tracks how market forecasts evolve over time using dbt snapshots.

## Data sources

| Source | What it provides |
|---|---|
| [BCB SGS API](https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados) | Daily Selic rate, daily USD/BRL PTAX rate, monthly IPCA |
| [BCB Focus / Olinda API](https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/) | Market analysts' median forecast for annual IPCA |
| [Yahoo Finance](https://pypi.org/project/yfinance/) | Daily closing prices for PETR4, VALE3, ITUB4, IBOVESPA |

None of these APIs require an API key.

## Architecture

```
BCB SGS API   BCB Focus API   Yahoo Finance
     |              |               |
     +--------------+---------------+
                    |
        Python ingestion scripts
        (incremental, append-only)
                    |
              BigQuery `raw` dataset
                    |
     dbt: staging -> intermediate -> marts
                    |
        BigQuery `marts` dataset (BI-ready)
                    |
              BI tool of your choice

dbt snapshot -> tracks how the Focus IPCA forecast
                for a given year changes over time

GitHub Actions -> runs the whole pipeline on a daily schedule
```

## Project structure

```
ingestion/                  Python scripts that load raw data into BigQuery
  config.py                 Shared constants (series codes, tickers, dataset names)
  bigquery_client.py        BigQuery read/write helpers
  ingest_bcb_sgs.py         Selic, USD/BRL, IPCA (incremental)
  ingest_bcb_focus.py       Focus IPCA forecasts (append-only, snapshotted by dbt)
  ingest_stock_prices.py    Daily stock prices (incremental)
  run_all.py                Runs all three ingestion scripts in sequence

models/
  staging/                  1:1 with source tables, light renaming/typing
  intermediate/              Business logic (long-format indicators, returns)
  marts/core/                BI-ready fact/dimension tables

snapshots/
  snapshot_focus_ipca.sql   Versioned history of the Focus median IPCA forecast

.github/workflows/pipeline.yml   Scheduled CI/CD pipeline
scripts/setup_bigquery_datasets.sh(.ps1)   One-time BigQuery dataset creation
scripts/local_env.sh(.ps1).example         Local dev environment template
```

---

## 1. What to do in Google Cloud (GCP)

### 1.0 Install and configure the Google Cloud CLI

Every command in this section uses the `gcloud` CLI (which also bundles the
`bq` command used later to create datasets). Install it once, on any OS,
before continuing:

1. Download and install it from the official docs:
   https://cloud.google.com/sdk/docs/install (installers for Windows,
   macOS and Linux — the Windows installer works the same whether you run
   it from PowerShell or Git Bash afterward).
2. Authenticate and pick a project:
   ```
   gcloud init
   ```
   This opens a browser window to log in with your Google account and lets
   you select (or create) the GCP project to use — the same project you'll
   reference as `YOUR_PROJECT_ID` throughout this README.
3. Verify both CLIs are available:
   ```
   gcloud --version
   bq version
   ```
   If `bq` isn't found, run `gcloud components install bq`.

### 1.1 Create a project

1. Go to the [GCP console](https://console.cloud.google.com/) and create a
   new project (or reuse an existing one). Note the **Project ID** (not the
   project name) — you'll need it everywhere below.
2. Attach a billing account to the project. BigQuery has an always-free tier
   (1 TB of queries/month, 10 GB of storage), so this project should cost
   $0 in normal use — but a project without billing runs in **Sandbox mode**,
   which auto-expires tables after 60 days and would silently break the
   incremental ingestion.

### 1.2 Enable the BigQuery API

```bash
gcloud config set project YOUR_PROJECT_ID
gcloud services enable bigquery.googleapis.com
```

### 1.3 Create a service account

This single service account is used both by the Python ingestion scripts and
by dbt. The `gcloud` CLI itself works the same on any OS — only the line
continuation character differs, so pick the block that matches your shell.

**macOS/Linux (bash):**

```bash
gcloud iam service-accounts create macro-dashboard-sa \
  --display-name="Macro Dashboard pipeline"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:macro-dashboard-sa@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/bigquery.dataEditor"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:macro-dashboard-sa@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
  --role="roles/bigquery.jobUser"
```

**Windows (PowerShell):**

```powershell
gcloud iam service-accounts create macro-dashboard-sa `
  --display-name="Macro Dashboard pipeline"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID `
  --member="serviceAccount:macro-dashboard-sa@YOUR_PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/bigquery.dataEditor"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID `
  --member="serviceAccount:macro-dashboard-sa@YOUR_PROJECT_ID.iam.gserviceaccount.com" `
  --role="roles/bigquery.jobUser"
```

### 1.4 Create a JSON key for the service account

**macOS/Linux (bash):**

```bash
gcloud iam service-accounts keys create sa-key.json \
  --iam-account=macro-dashboard-sa@YOUR_PROJECT_ID.iam.gserviceaccount.com
```

**Windows (PowerShell):**

```powershell
gcloud iam service-accounts keys create sa-key.json `
  --iam-account=macro-dashboard-sa@YOUR_PROJECT_ID.iam.gserviceaccount.com
```

You'll use its
contents in two places: your local machine (step 3) and a GitHub secret
(step 2).

> **Security note:** a downloadable JSON key is the simplest option to get started with. For a production system, the recommended approach is [Workload Identity Federation](https://github.com/google-github-actions/auth#setting-up-workload-identity-federation), which lets GitHub Actions authenticate without a long-lived key at all.

---

## 2. What to do in GitHub

1. Create a new repository and push this project to it.
2. Go to **Settings → Secrets and variables → Actions → New repository
   secret** and add:
   - `GCP_PROJECT_ID` — your GCP project ID.
   - `GCP_SA_KEY` — the **entire contents** of `sa-key.json` (open the file,
     copy everything, paste it as the secret value).
3. Go to **Settings → Actions → General** and confirm Actions are allowed to
   run for this repository.
4. The daily `schedule` trigger in `.github/workflows/pipeline.yml` is
   commented out on purpose, so this stays a portfolio piece that doesn't
   run unattended (and doesn't consume BigQuery/API usage) on its own.
   Trigger it manually from the **Actions** tab via **Run workflow**
   (enabled by the `workflow_dispatch` trigger) to demonstrate it. Uncomment
   the `schedule:` block if you want it to run automatically again.

---

## 3. Local development setup

### 3.1 Variables

A ready-to-copy template for the commands below is provided in
`scripts/local_env.sh.example` (bash) and `scripts/local_env.ps1.example`
(PowerShell). Copy the one for your shell, fill in your real
`GCP_PROJECT_ID` and `GCP_KEYFILE_PATH`, and either `source` it (bash) or
dot-source it (PowerShell) whenever you open a new terminal:

```bash
cp scripts/local_env.sh.example scripts/local_env.sh   # edit it, then:
source scripts/local_env.sh
```

```powershell
Copy-Item scripts\local_env.ps1.example scripts\local_env.ps1   # edit it, then:
. .\scripts\local_env.ps1
```

Your copy (`scripts/local_env.sh` / `scripts/local_env.ps1`) is gitignored
since it contains a real project ID and a local file path — only the
`.example` templates are committed.

The commands the template runs, broken down manually:

**macOS/Linux (bash):**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# dbt profile
mkdir -p ~/.dbt
if [ ! -f ~/.dbt/profiles.yml ]; then
    cp profiles.yml.example ~/.dbt/profiles.yml
else
    echo "~/.dbt/profiles.yml already exists — leaving it untouched."
fi

export GCP_PROJECT_ID="your-project-id"
export GCP_KEYFILE_PATH="C:\Users\you\path\to\sa-key.json"

dbt deps
dbt debug  # verifies the BigQuery connection
```

> **Using Git Bash on Windows?** `dbt`/`python` installed via the Windows
> installer are native Windows binaries, not MSYS — they can't resolve
> POSIX-style paths like `/c/Users/...`. Export `GCP_KEYFILE_PATH` using a
> Windows-style path instead (forward slashes are fine, no escaping needed):
>
> `export GCP_KEYFILE_PATH="C:/Users/you/path/to/sa-key.json"`
>
> Using a `/c/...` path here is a common cause of `dbt debug` failing with
> `'NoneType' object has no attribute 'close'` — that error is dbt-bigquery
> masking a failed credentials load.

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# dbt profile
New-Item -ItemType Directory -Force "$env:USERPROFILE\.dbt" | Out-Null
if (-not (Test-Path "$env:USERPROFILE\.dbt\profiles.yml")) {
    Copy-Item profiles.yml.example "$env:USERPROFILE\.dbt\profiles.yml"
}

$env:GCP_PROJECT_ID = "your-project-id"
$env:GCP_KEYFILE_PATH = "C:\absolute\path\to\sa-key.json"

dbt deps
dbt debug   # verifies the BigQuery connection
```

> If PowerShell blocks the activation script with an execution-policy error,
> run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that
> terminal first, then retry `.venv\Scripts\Activate.ps1`.

### 3.2 Create the BigQuery datasets

This step only needs `gcloud`/`bq` to be authenticated (already done in
1.0):

**macOS/Linux (bash):**

```bash
./scripts/setup_bigquery_datasets.sh
```

**Windows (PowerShell):**

```powershell
.\scripts\setup_bigquery_datasets.ps1
```

This creates six datasets: `raw`, `staging`, `intermediate`, `marts`,
`snapshots`, and `dbt_dev` (dbt's fallback dataset).

The commands the template runs, broken down manually:

**macOS/Linux (bash):**

```bash
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before running this script}"
LOCATION="${BQ_LOCATION:-US}"

for dataset in raw staging intermediate marts snapshots dbt_dev; do
    echo "Creating dataset ${PROJECT_ID}:${dataset} (location=${LOCATION})..."
    bq mk --location="${LOCATION}" --dataset "${PROJECT_ID}:${dataset}"
done
```

**Windows (PowerShell):**

```powershell
if (-not $env:GCP_PROJECT_ID) {
    Write-Error "Set GCP_PROJECT_ID before running this script."
    exit 1
}

$Location = if ($env:BQ_LOCATION) { $env:BQ_LOCATION } else { "US" }

foreach ($dataset in "raw","staging","intermediate","marts","snapshots","dbt_dev") {
    Write-Host "Creating dataset $($env:GCP_PROJECT_ID):$dataset (location=$Location)..."
    bq mk --location=$Location --dataset "$($env:GCP_PROJECT_ID):$dataset"
}

```

### 3.3 Populating the datasets

From here on, the commands are identical on every OS (same Python/dbt CLI
invocation, no shell-specific syntax):

Run the ingestion scripts once to populate the `raw` dataset. `run_all` just
calls the three scripts below in sequence — run it directly, or run any of
the three individually if you only need to (re)load one source:

```
python -m ingestion.run_all
```

```
python -m ingestion.ingest_bcb_sgs
python -m ingestion.ingest_bcb_focus
python -m ingestion.ingest_stock_prices
```

### 3.4 dbt

Then build the dbt models. `dbt build` runs models, snapshots and tests
together in dependency order (via `ref()`), so the snapshot always runs
*after* the staging model it reads from:

```
dbt build
```

Browse the generated docs:

```
dbt docs generate
dbt docs serve
```

> Note: `dbt docs generate && dbt docs serve` (chaining with `&&`) works in
> bash but not in Windows PowerShell 5.1 — run the two commands separately
> as shown above, or use `;` between them in PowerShell.

---

## 4. Using the APIs — what you actually need to do

- **BCB SGS and Focus APIs**: nothing to sign up for. They're public REST
  endpoints maintained by the Brazilian Central Bank. The ingestion scripts
  already call them correctly — just make sure outbound HTTPS requests
  aren't blocked by your network/firewall.
- **Yahoo Finance (via `yfinance`)**: also no key required. It wraps a
  public Yahoo endpoint. Because the ingestion script only fetches days it
  doesn't already have (incremental by ticker), a scheduled daily run stays
  well within safe request volumes and shouldn't trigger rate limiting.

## 5. Data model — from raw API responses to BI-ready tables

This section walks through what the data actually looks like at every stage
of the pipeline, and what dbt is doing to it at each step. The general
shape — `raw` → `staging` → `intermediate` → `marts` — is the standard dbt
layering convention:

- **raw**: whatever the source API gives us, untouched.
- **staging**: one view per raw table, renamed/typed, still no business logic.
  This is an insulation layer — if a source API ever changes a column name,
  only the corresponding staging model needs to change, nothing downstream.
- **intermediate**: reusable transformations (reshaping, calculations) that
  are too complex or too shared to belong in a single final table.
- **marts**: the tables a BI tool or analyst actually queries. Denormalized,
  named for the business concept they represent, safe to treat as a stable
  contract.

### 5.1 Raw layer (`raw` dataset)

Written directly by the Python ingestion scripts via
`bigquery.Client.load_table_from_dataframe`, with BigQuery auto-detecting
column types from the pandas dataframe. No transformation happens here —
this is a landing zone, and every table is append-only.

| Table | Columns | What each row means |
|---|---|---|
| `selic_daily` | `reference_date` (DATE), `value` (FLOAT) | The Selic policy rate (% p.a.) in effect on `reference_date`. |
| `cambio_ptax_daily` | `reference_date` (DATE), `value` (FLOAT) | The USD/BRL PTAX selling rate on `reference_date`. |
| `ipca_monthly` | `reference_date` (DATE), `value` (FLOAT) | The IPCA inflation rate (%) for the month starting on `reference_date`. |
| `focus_ipca_expectations` | `forecast_date` (DATE), `target_year` (INT), `median_forecast` (FLOAT), `ingested_at` (DATE) | On `forecast_date`, the market's median analyst forecast for annual IPCA in `target_year`. Unlike the other tables, this one is appended in full on every run (not incrementally) — each run is a new point-in-time snapshot of "what the market currently expects for each year," which is what makes the dbt snapshot in section 5.4 meaningful. |
| `stock_prices` | `reference_date` (DATE), `ticker` (STRING), `close_price` (FLOAT) | The closing price of `ticker` on `reference_date`. |

### 5.2 Staging layer (`staging` dataset, `models/staging/`)

Each model here is a thin `select` over exactly one raw table: rename the
generic `value`/`valor` column to something self-describing, cast types,
nothing else — no joins, no filtering, no calculations.

| Model | Reads from | Columns produced |
|---|---|---|
| `stg_bcb__selic` | `selic_daily` | `reference_date`, `selic_rate` |
| `stg_bcb__cambio` | `cambio_ptax_daily` | `reference_date`, `usd_brl_rate` |
| `stg_bcb__ipca` | `ipca_monthly` | `reference_date`, `ipca_monthly_rate` |
| `stg_bcb__focus_ipca` | `focus_ipca_expectations` | `forecast_date`, `target_year`, `median_forecast`, `ingested_at` |
| `stg_market__stock_prices` | `stock_prices` | `reference_date`, `ticker`, `close_price` |

Materialized as BigQuery **views** (see `+materialized: view` in
`dbt_project.yml`) — cheap to keep in sync since they're just a saved query,
recomputed on read.

### 5.3 Intermediate layer (`intermediate` dataset, `models/intermediate/`)

This is where the first real transformations happen.

**`int_macro_indicators_daily`** — unions `stg_bcb__selic`, `stg_bcb__cambio`
and `stg_bcb__ipca` into one **long-format** (a.k.a. "tidy") table instead of
three separate wide tables:

| Column | Meaning |
|---|---|
| `reference_date` | The date the reading applies to. |
| `indicator_name` | One of `'selic'`, `'usd_brl'`, `'ipca'`. |
| `indicator_value` | The value of that indicator on that date. |

Reshaping into long format means a BI tool can filter/group by
`indicator_name` and plot several indicators on the same chart without
writing a separate query — or a separate join — per indicator. This is a
standard trade-off: wide format is easier to read by eye, long format is
easier to aggregate and visualize generically.

**`int_stock_returns`** — reads from `stg_market__stock_prices` and computes
each ticker's day-over-day return:

| Column | Meaning |
|---|---|
| `ticker` | The stock/index ticker. |
| `reference_date` | The trading day. |
| `close_price` | Passed through from staging. |
| `daily_return` | `close_price / previous_day_close_price - 1`, computed with a `lag()` window function partitioned by `ticker`. |

This model is materialized as **incremental** (`+materialized: incremental`
in the model config) instead of a view: because it involves a window
function, dbt only reprocesses the last 5 days of data on each run (see the
comment in `models/intermediate/int_stock_returns.sql`) rather than
recomputing the entire history every time — the 5-day lookback exists so
`lag()` has the prior day's price available even for the first row of a
run, since that neighboring row lives in data already sitting in the target
table, not in the freshly-fetched batch.

### 5.4 Marts layer (`marts` dataset, `models/marts/core/`)

The tables meant to be queried directly by a BI tool, materialized as
BigQuery **tables** (not views) so queries against them don't re-run all the
upstream logic every time.

| Model | Reads from | Columns | What it's for |
|---|---|---|---|
| `dim_assets` | `stg_market__stock_prices` | `ticker`, `asset_name` | A dimension table mapping each ticker to a human-readable name (e.g. `PETR4.SA` → "Petrobras PN"), for joining onto fact tables in a BI tool. |
| `fct_macro_indicators` | `int_macro_indicators_daily` | `reference_date`, `indicator_name`, `indicator_value` | Pass-through of the long-format macro data — the table a dashboard would query to chart Selic/USD/IPCA over time. |
| `fct_stock_prices` | `int_stock_returns` | `ticker`, `reference_date`, `close_price`, `daily_return`, `cumulative_return` | Adds `cumulative_return` (a running `sum(daily_return)` window function per ticker) on top of the intermediate layer — the main fact table for stock performance analysis. |
| `fct_ipca_forecast_vs_actual` | `snapshot_focus_ipca` (see 5.5) + `stg_bcb__ipca` | `target_year`, `forecast_date`, `median_forecast`, `ipca_actual_yearly` | For each `target_year`, compares what the market predicted (from the *versioned* Focus snapshot, not the raw staging table) against the realized yearly IPCA (summed from the monthly staging data — an approximation, since it ignores compounding). This is the table that answers "how good were the market's inflation forecasts?" |

### 5.5 Snapshot — tracking how forecasts change over time

`snapshots/snapshot_focus_ipca.sql` is not a model — it's a dbt **snapshot**,
which implements a type-2 slowly changing dimension. Every time it runs, it
takes the *latest* `median_forecast` per `target_year` from
`stg_bcb__focus_ipca`, and:

- if it's the first time seeing a given `target_year`, inserts a new row;
- if `median_forecast` for a `target_year` **hasn't changed** since the last
  run, does nothing;
- if it **has changed**, closes out the old row (`dbt_valid_to` is set) and
  inserts a new one (`dbt_valid_from` is set to now).

dbt adds these bookkeeping columns automatically: `dbt_scd_id`,
`dbt_updated_at`, `dbt_valid_from`, `dbt_valid_to`. The result is a full
history of how the market's inflation forecast for a given year evolved —
something you could never get from `stg_bcb__focus_ipca` alone, since that
table only tells you what was forecast *as of the most recent staging
build*, not how the number moved over the months leading up to it. This is
also why `fct_ipca_forecast_vs_actual` (5.4) reads from the snapshot instead
of straight from staging.

## dbt command reference

| Command | What it does |
|---|---|
| `dbt deps` | Installs the `dbt_utils` package |
| `dbt build` | Runs models + tests + snapshots in dependency order |
| `dbt snapshot` | Captures the current Focus IPCA forecast into `snapshot_focus_ipca` |
| `dbt test` | Runs schema/data tests only |
| `dbt docs generate && dbt docs serve (dbt docs generate ; dbt docs serve)` | Generates and serves the documentation site |
