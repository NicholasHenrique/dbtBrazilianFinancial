with source as (
    select * from {{ source('market_raw', 'stock_prices') }}
),

renamed as (
    select
        reference_date,
        ticker,
        close_price
    from source
)

select * from renamed