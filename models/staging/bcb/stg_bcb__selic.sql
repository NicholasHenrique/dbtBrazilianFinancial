with source as (
    select * from {{ source('bcb_raw', 'selic_daily') }}
),

renamed as (
    select
        reference_date,
        value as selic_rate
    from source
)

select * from renamed