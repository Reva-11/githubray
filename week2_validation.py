"""Write structured Week 2 validation checks to reports/week2_validation.txt."""

from decimal import Decimal
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "warehouse" / "finops.duckdb"
REPORT = ROOT / "reports" / "week2_validation.txt"


def actual_decimal(connection, query: str) -> Decimal:
    value = connection.execute(query).fetchone()[0]
    return Decimal(str(value)) if value is not None else Decimal("0")


def main() -> None:
    if not DATABASE.is_file():
        raise FileNotFoundError(DATABASE)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(DATABASE), read_only=True)
    checks = []
    try:
        billing_rows = connection.execute("select count(*) from focus_billing").fetchone()[0]
        usage_rows = connection.execute("select count(*) from daily_usage").fetchone()[0]
        duplicate_ids = connection.execute(
            "select count(*) from (select ChargeId from focus_billing group by ChargeId having count(*) > 1)"
        ).fetchone()[0]
        aws_cost = actual_decimal(
            connection, "select sum(BilledCost) from focus_billing where ProviderName='AWS'"
        )
        azure_cost = actual_decimal(
            connection, "select sum(BilledCost) from focus_billing where ProviderName='Azure'"
        )
        total_cost = actual_decimal(connection, "select sum(BilledCost) from focus_billing")
        correction_count = connection.execute(
            "select count(*) from focus_billing where is_correction"
        ).fetchone()[0]
        purchase_count = connection.execute(
            "select count(*) from focus_billing where ChargeCategory='Purchase'"
        ).fetchone()[0]
        out_of_period_count = connection.execute(
            "select count(*) from focus_billing where is_out_of_period"
        ).fetchone()[0]
        null_billing_account = connection.execute(
            "select count(*) from focus_billing where BillingAccountId is null"
        ).fetchone()[0]

        checks.extend(
            [
                ("Billing row count", "40000", str(billing_rows), billing_rows == 40000),
                ("Daily usage row count", "90", str(usage_rows), usage_rows == 90),
                ("Duplicate ChargeId count", "0", str(duplicate_ids), duplicate_ids == 0),
                ("AWS BilledCost", "15637.79", f"{aws_cost:.2f}", abs(aws_cost - Decimal("15637.79")) <= Decimal("0.01")),
                ("Azure BilledCost", "16296.08", f"{azure_cost:.2f}", abs(azure_cost - Decimal("16296.08")) <= Decimal("0.01")),
                ("Total BilledCost", "31933.88", f"{total_cost:.2f}", abs(total_cost - Decimal("31933.88")) <= Decimal("0.01")),
                ("Correction rows", "352", str(correction_count), correction_count == 352),
                ("Purchase rows", "582", str(purchase_count), purchase_count == 582),
                ("Out-of-period rows", "0", str(out_of_period_count), out_of_period_count == 0),
                ("Null BillingAccountId rows", "not fabricated", str(null_billing_account), null_billing_account == 20000),
            ]
        )

        with REPORT.open("w", encoding="utf-8") as target:
            target.write("FinOpsFlow Week 2 validation\n")
            target.write("check|expected|actual|PASS/FAIL\n")
            for name, expected, actual, passed in checks:
                target.write(f"{name}|{expected}|{actual}|{'PASS' if passed else 'FAIL'}\n")
    finally:
        connection.close()

    failed = [check for check in checks if not check[3]]
    print(f"Wrote {REPORT}")
    for name, expected, actual, passed in checks:
        print(f"{name}: expected={expected}, actual={actual}, {'PASS' if passed else 'FAIL'}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
