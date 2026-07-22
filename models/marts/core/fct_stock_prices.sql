select
    ticker,
    reference_date,
    close_price,
    daily_return,
    sum(daily_return) over (
        partition by ticker order by reference_date
    ) as cumulative_return
from {{ ref('int_stock_returns') }}