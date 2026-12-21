select ChargeId
from {{ ref('stg_focus_billing') }}
where is_out_of_period = true
