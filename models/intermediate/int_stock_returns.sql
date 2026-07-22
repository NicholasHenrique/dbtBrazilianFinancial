{{
    config(
        materialized='incremental',
        unique_key=['ticker', 'reference_date']
    )
}}

-- The 5-day lookback re-processes recently loaded rows so that daily_return,
-- which depends on the previous day's price via lag(), stays correct at the
-- boundary of each incremental run instead of only seeing brand-new rows.
with prices as (
    select * from {{ ref('stg_market__stock_prices') }}
    {% if is_incremental() %}
    where reference_date >= (
        select date_sub(max(reference_date), interval 5 day)
        from {{ this }}
    )
    {% endif %}
)

select
    ticker,
    reference_date,
    close_price,
    close_price / lag(close_price) over (
        partition by ticker order by reference_date
    ) - 1 as daily_return
from prices