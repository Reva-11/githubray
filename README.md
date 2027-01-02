# Apache Superset for FinOpsFlow

This scaffold uses Apache Superset with DuckDB and mounts
`data/warehouse/finops.duckdb` read-only. The shared-cost models and datasets
will be available after `raw.shared_db_costs` and `raw.daily_active_users`
are supplied and the dbt models build successfully.

## Start Superset

From the project root in PowerShell:

```powershell
Copy-Item superset\.env.example superset\.env
# Edit superset\.env and set strong, private values for SUPERSET_SECRET_KEY
# and SUPERSET_ADMIN_PASSWORD. Do not commit superset\.env.
docker compose --env-file superset\.env -f superset\docker-compose.yml up --build -d
docker compose --env-file superset\.env -f superset\docker-compose.yml exec superset /bin/sh -c 'superset fab create-admin --username "$SUPERSET_ADMIN_USERNAME" --firstname FinOps --lastname Admin --email "$SUPERSET_ADMIN_EMAIL" --password "$SUPERSET_ADMIN_PASSWORD"'
```

The admin command reads credentials from the container environment populated
by `superset/.env`. Then open `http://localhost:8088` and sign in.

## Add the DuckDB database connection

1. In Superset, open **Settings → Database Connections → + Database**.
2. Select **DuckDB**.
3. Use this SQLAlchemy URI:

   ```text
   duckdb:////app/warehouse/finops.duckdb?read_only=true
   ```

4. Test the connection and save it.

The Superset image installs `duckdb-engine` in its Dockerfile. It uses the same
warehouse file as dbt. Avoid running dbt writes while Superset queries the
read-only mount if DuckDB reports a file lock.

## Register datasets

In **Data → Datasets → + Dataset**, select the DuckDB connection and register:

- `main.fct_tenant_unit_cost_daily`
- `main.mart_unit_cost_monthly`

The daily fact includes a `__UNALLOCATED__` bucket for dates with costs but no
DAU. Filter it out of tenant-specific charts when appropriate.
When a user appears under multiple tenants on one date, the dbt models assign
that user to the lexicographically smallest tenant ID. Global DAU is counted
distinct from raw user rows; this keeps the tenant allocation shares summing to
one without double-counting that user.

## Build charts and dashboard

Create these charts:

1. **Cost per DAU trend** — Line chart on `fct_tenant_unit_cost_daily`;
   time column `activity_date`, metric `AVG(cost_per_dau)`, series `tenant_id`.
2. **Allocated cost by tenant** — Stacked area chart on
   `fct_tenant_unit_cost_daily`; time column `activity_date`, metric
   `SUM(allocated_cost)`, series `tenant_id`.
3. **Unallocated cost** — Bar chart on `fct_tenant_unit_cost_daily`;
   time column `activity_date`, metric `SUM(unallocated_cost)`, filter
   `tenant_id = __UNALLOCATED__`.
4. **Top 10 tenants by cost per DAU** — Table on `mart_unit_cost_monthly`;
   metrics `SUM(total_cost)` and `AVG(cost_per_dau)`, group by `tenant_id`,
   sort cost per DAU descending, row limit 10. Exclude `__UNALLOCATED__` from
   this tenant ranking.

Save each chart, create one dashboard, and add the four charts. Add native
dashboard **Date Range** and **Select** filters, scoped to `activity_date` and
`tenant_id`; scope them to the relevant charts. The monthly table can use its
`month` column when included in the filter scope.

## Shut down

```powershell
docker compose --env-file superset\.env -f superset\docker-compose.yml down
```

## Source requirements before building

The current warehouse has no `raw.shared_db_costs` or
`raw.daily_active_users` tables. The current usage CSV is aggregate-only and
cannot support tenant allocation. Supply the two raw tables before running
the allocation build. Set `shared_db_cost_categories` in
`dbt/dbt_project.yml` to the confirmed values before running tests; no category
allow-list has been guessed.

## Week 4 verification status

- DuckDB source check: no `raw` schema or `raw.shared_db_costs` /
  `raw.daily_active_users` tables exist.
- Allocation mart check: `main.fct_tenant_unit_cost_daily` and
  `main.mart_unit_cost_monthly` do not exist.
- Cost-category variable: still the fail-closed sentinel
  `__SET_CONFIRMED_SHARED_DB_COST_CATEGORIES__`; no category list was invented.
- Docker: the Docker CLI is unavailable in this Windows environment, so the
  image could not be built or Superset started.
- Superset image version: `apache/superset:4.1.1`.
- Driver versions: `duckdb==2.0.1` and `duckdb-engine==0.17.0` are pinned in
  the Dockerfile. This pairing could not be runtime-verified because Docker
  is unavailable. No mount or warehouse compatibility has been changed.
