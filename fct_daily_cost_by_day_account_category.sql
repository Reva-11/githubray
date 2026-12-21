select
    cast(ChargePeriodStart as date) as Day,
    account_key as AccountKey,
    account_source as AccountSource,
    SubAccountId,
    ServiceCategory,
    sum(BilledCost) as BilledCost,
    sum(EffectiveCost) as EffectiveCost,
    count(*) as ChargeRowCount
from {{ ref('stg_focus_billing') }}
group by
    cast(ChargePeriodStart as date),
    account_key,
    account_source,
    SubAccountId,
    ServiceCategory
