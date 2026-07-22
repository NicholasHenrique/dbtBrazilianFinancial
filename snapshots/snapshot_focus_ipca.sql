{% snapshot snapshot_focus_ipca %}

{{
    config(
        target_schema='snapshots',
        unique_key='target_year',
        strategy='check',
        check_cols=['median_forecast']
    )
}}

-- One row per target_year, taken from the latest forecast_date available.
-- Running this snapshot on a schedule builds a history of how the market's
-- median IPCA forecast for a given year shifted over time.
select
    target_year,
    forecast_date,
    median_forecast
from {{ ref('stg_bcb__focus_ipca') }}
where forecast_date = (
    select max(forecast_date) from {{ ref('stg_bcb__focus_ipca') }}
)

{% endsnapshot %}