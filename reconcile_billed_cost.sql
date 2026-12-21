select
    1
where (
    select round(sum(BilledCost), 2)
    from {{ ref('fct_daily_cost_by_day_account_category') }}
) != (
    select round(sum(BilledCost), 2)
    from {{ ref('stg_focus_billing') }}
)
