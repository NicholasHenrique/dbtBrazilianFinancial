select
    reference_date,
    indicator_name,
    indicator_value
from {{ ref('int_macro_indicators_daily') }}