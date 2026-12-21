select
    cast(ChargeId as varchar) as ChargeId,
    cast(ProviderName as varchar) as ProviderName,
    nullif(cast(BillingAccountId as varchar), '') as BillingAccountId,
    nullif(cast(SubAccountId as varchar), '') as SubAccountId,
    coalesce(
        nullif(cast(BillingAccountId as varchar), ''),
        nullif(cast(SubAccountId as varchar), '')
    ) as account_key,
    case
        when nullif(cast(BillingAccountId as varchar), '') is not null
            then 'BillingAccountId'
        else 'SubAccountId'
    end as account_source,
    nullif(cast(SubAccountName as varchar), '') as SubAccountName,
    cast(ServiceName as varchar) as ServiceName,
    cast(ServiceCategory as varchar) as ServiceCategory,
    cast(ChargePeriodStart as date) as ChargePeriodStart,
    cast(ChargePeriodEnd as date) as ChargePeriodEnd,
    cast(ConsumedQuantity as decimal(38,12)) as ConsumedQuantity,
    cast(BilledCost as decimal(38,12)) as BilledCost,
    cast(EffectiveCost as decimal(38,12)) as EffectiveCost,
    cast(BillingCurrency as varchar) as BillingCurrency,
    cast(ChargeCategory as varchar) as ChargeCategory,
    cast(ChargeClass as varchar) as ChargeClass,
    cast(ResourceId as varchar) as ResourceId,
    cast(Tags as varchar) as Tags,
    cast(is_correction as boolean) as is_correction,
    cast(is_zero_cost as boolean) as is_zero_cost,
    cast(is_unmapped_service as boolean) as is_unmapped_service,
    cast(is_out_of_period as boolean) as is_out_of_period,
    cast(is_service_category_derived as boolean) as is_service_category_derived
from {{ source('finops', 'focus_billing') }}
