select distinct
    cast(ServiceName as varchar) as ServiceName,
    cast(ServiceCategory as varchar) as ServiceCategory
from {{ ref('stg_focus_billing') }}
