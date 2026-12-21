select
    cast(UsageDate as date) as UsageDate,
    cast(PremiumActiveUsers as bigint) as PremiumActiveUsers,
    cast(FreeActiveUsers as bigint) as FreeActiveUsers,
    cast(TotalActiveUsers as bigint) as TotalActiveUsers,
    cast(NewPremiumSignups as bigint) as NewPremiumSignups
from {{ source('finops', 'daily_usage') }}
