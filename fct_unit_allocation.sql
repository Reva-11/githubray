-- Shared compute and database cost, split equally across daily active users.
with c as (select Day, sum(BilledCost) as SharedCost from {{ ref('fct_daily_cost_by_day_account_category') }}
  where ServiceCategory in ('Compute','Databases') group by Day)
select c.Day, c.SharedCost, c.SharedCost/nullif(u.TotalActiveUsers,0) as SharedCostPerUser,
  c.SharedCost*u.PremiumActiveUsers/nullif(u.TotalActiveUsers,0) as PremiumAllocatedCost
from c join {{ ref('stg_daily_usage') }} u on c.Day=u.UsageDate
