-- The usage source has no provider/account key, so unit economics is joined on date
-- only. This intentionally does not synthesize provider or account values.
select
    cost.Day,
    null::varchar as ProviderKey,
    cost.BilledCost,
    cost.EffectiveCost,
    usage.PremiumActiveUsers,
    usage.FreeActiveUsers,
    usage.TotalActiveUsers,
    usage.NewPremiumSignups,
    cost.BilledCost / nullif(usage.TotalActiveUsers, 0) as CostPerActiveUser,
    cost.BilledCost / nullif(usage.PremiumActiveUsers, 0) as CostPerPremiumUser
from (
    select
        Day,
        sum(BilledCost) as BilledCost,
        sum(EffectiveCost) as EffectiveCost
    from {{ ref('fct_daily_cost_by_day_account_category') }}
    group by Day
) cost
inner join {{ ref('stg_daily_usage') }} usage
    on cost.Day = usage.UsageDate
