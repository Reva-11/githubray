# FinOpsFlow: Week 1 Report

> **Status:** ✅ Complete (ingestion, normalization, warehouse load, validation)
> **Next up:** FOCUS mapping and flags, dbt models and tests, cost and anomaly summaries

---

## 1. Summary

The Week 1 ingestion pipeline ran against the provided billing and business usage CSVs. It:

1. Streamed and normalized the billing data
2. Wrote month-partitioned Parquet files
3. Loaded the results into DuckDB
4. Ran the validation checks, all of which passed

---

## 2. Key Numbers

| Metric | Value |
| :--- | ---: |
| Billing rows | **40,000** |
| Daily usage rows | **90** |
| Nulls in billing columns | **0** |
| Duplicate `ChargeId` values | **0** |
| AWS `BilledCost` | **$15,637.79** |
| Azure `BilledCost` | **$16,296.08** |
| Total `BilledCost` | **$31,933.88** |

> ⚠️ **Note:** AWS plus Azure sums to $31,933.87. The one-cent difference is likely rounding from unrounded source values. See [Open Items](#6-open-items).

---

## 3. Validation Results

| # | Check | Result |
| :-: | :--- | :-: |
| 1 | Billing row count loaded | ✅ PASS |
| 2 | Daily usage row count loaded | ✅ PASS |
| 3 | No nulls in billing columns | ✅ PASS |
| 4 | No duplicate `ChargeId` values | ✅ PASS |
| 5 | Cost totals by provider | ✅ PASS |

---

## 4. Pipeline

```
Raw CSVs  ──►  normalize.py  ──►  Parquet (partitioned)  ──►  load_duckdb.py  ──►  DuckDB  ──►  validate_data.py
```

| Step | Script | Output |
| :--- | :--- | :--- |
| Normalize | `src/normalize.py` | Month-partitioned billing Parquet |
| Load | `src/load_duckdb.py` | DuckDB tables |
| Validate | `src/validate_data.py` | Pass/fail checks |

---

## 5. Project Layout

```
finops-flow/
├── data/
│   ├── raw/
│   │   ├── cloud_billing_focus.csv
│   │   └── business_usage_daily.csv
│   ├── parquet/
│   │   └── focus_billing/
│   │       └── ChargePeriodMonth=YYYY-MM/
│   └── warehouse/
│       └── finops.duckdb
│           ├── focus_billing
│           └── daily_usage
├── src/
│   ├── normalize.py
│   ├── load_duckdb.py
│   └── validate_data.py
└── requirements.txt
```

### Re-run on Windows

Run from the project root in PowerShell:

```powershell
python -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\normalize.py
.\.venv\Scripts\python.exe src\load_duckdb.py
.\.venv\Scripts\python.exe src\validate_data.py
```

**Prerequisite:** both source CSVs must be in `data/raw/` with the filenames shown above.

---

## 6. Open Items

| Priority | Item | Action |
| :-: | :--- | :--- |
| 🔴 High | Total cost is off by $0.01 | Confirm the rounding in `normalize.py` before anyone uses the total |
| 🟡 Medium | "Expected checks: PASS" lacks detail | Attach the validation output or the list of assertions and thresholds |
| 🟡 Medium | Daily usage row count (90) is unexplained | Document the date range and scope so a reviewer can sanity-check it |
| 🟢 Low | Setup steps skip venv creation | Add `python -m venv .venv` before the install step |

---

## 7. Scope

**Covered in Week 1:** ingestion, normalization, Parquet output, DuckDB load, validation.

**Not yet implemented:** FOCUS mapping and flags, dbt models and tests, cost and anomaly summaries.

---

<sub>FinOpsFlow · Week 1 Report · Prepared 19 Dec 2026</sub>
