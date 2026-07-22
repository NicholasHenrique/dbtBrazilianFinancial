with forecasts as (
    select
        target_year,
        forecast_date,
        median_forecast
    from {{ ref('snapshot_focus_ipca') }}
),

-- Sum of monthly rates approximates the yearly IPCA; it ignores compounding,
-- which is an acceptable simplification for comparing against the forecast.
actuals as (
    select
        extract(year from reference_date) as target_year,
        sum(ipca_monthly_rate) as ipca_actual_yearly
    from {{ ref('stg_bcb__ipca') }}
    group by 1
)

select
    f.target_year,
    f.forecast_date,
    f.median_forecast,
    a.ipca_actual_yearly
from forecasts f
left join actuals a using (target_year)