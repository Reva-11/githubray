select
    ChargeId
from {{ ref('stg_focus_billing') }}
where ChargeCategory = 'Usage'
  and BilledCost is null
