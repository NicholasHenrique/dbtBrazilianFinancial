select distinct
    ticker,
    case
        when ticker = '^BVSP' then 'Ibovespa Index'
        when ticker = 'PETR4.SA' then 'Petrobras PN'
        when ticker = 'VALE3.SA' then 'Vale ON'
        when ticker = 'ITUB4.SA' then 'Itau Unibanco PN'
        else ticker
    end as asset_name
from {{ ref('stg_market__stock_prices') }}