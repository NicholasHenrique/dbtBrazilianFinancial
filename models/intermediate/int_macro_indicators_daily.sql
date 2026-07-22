with selic as (
    select reference_date, 'selic' as indicator_name, selic_rate as indicator_value
    from {{ ref('stg_bcb__selic') }}
),

cambio as (
    select reference_date, 'usd_brl' as indicator_name, usd_brl_rate as indicator_value
    from {{ ref('stg_bcb__cambio') }}
),

ipca as (
    select reference_date, 'ipca' as indicator_name, ipca_monthly_rate as indicator_value
    from {{ ref('stg_bcb__ipca') }}
)

select * from selic
union all
select * from cambio
union all
select * from ipca