with source as (
    select * from {{ source('bcb_raw', 'focus_ipca_expectations') }}
),

renamed as (
    select
        forecast_date,
        target_year,
        median_forecast,
        ingested_at
    from source
)

select * from renamed