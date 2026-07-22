with source as (
    select * from {{ source('bcb_raw', 'cambio_ptax_daily') }}
),

renamed as (
    select
        reference_date,
        value as usd_brl_rate
    from source
)

select * from renamed