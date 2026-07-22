with source as (
    select * from {{ source('bcb_raw', 'ipca_monthly') }}
),

renamed as (
    select
        reference_date,
        value as ipca_monthly_rate
    from source
)

select * from renamed