"""Print Week 1 row, null, duplicate, and billing-cost checks."""

import argparse
from decimal import Decimal
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_BILLED_COST = Decimal("31933.88")
EXPECTED_COST_TOLERANCE = Decimal("1.00")


def validate(database: Path, expect_sample: bool = False) -> bool:
    if not database.is_file():
        raise FileNotFoundError(f"DuckDB warehouse not found: {database}")
    connection = duckdb.connect(str(database), read_only=True)
    try:
        billing_rows = connection.execute(
            "SELECT COUNT(*) FROM focus_billing"
        ).fetchone()[0]
        usage_rows = connection.execute("SELECT COUNT(*) FROM daily_usage").fetchone()[0]
        columns = [
            row[0]
            for row in connection.execute("DESCRIBE focus_billing").fetchall()
        ]
        print(f"focus_billing rows: {billing_rows:,}")
        print(f"daily_usage rows:   {usage_rows:,}")
        print("focus_billing null counts:")
        for column in columns:
            quoted = '"' + column.replace('"', '""') + '"'
            nulls = connection.execute(
                f"SELECT COUNT(*) - COUNT({quoted}) FROM focus_billing"
            ).fetchone()[0]
            print(f"  {column}: {nulls:,}")

        duplicate_ids = connection.execute(
            """
            SELECT COUNT(*) FROM (
                SELECT ChargeId
                FROM focus_billing
                GROUP BY ChargeId
                HAVING COUNT(*) > 1
            )
            """
        ).fetchone()[0]
        provider_costs = connection.execute(
            """
            SELECT ProviderName, SUM(BilledCost) AS BilledCost
            FROM focus_billing
            GROUP BY ProviderName
            ORDER BY ProviderName
            """
        ).fetchall()
        total_cost = connection.execute(
            "SELECT SUM(BilledCost) FROM focus_billing"
        ).fetchone()[0]
        print(f"Duplicate ChargeId values: {duplicate_ids:,}")
        print("BilledCost by ProviderName:")
        for provider, cost in provider_costs:
            print(f"  {provider}: {cost:,.2f}")
        print(f"Total BilledCost: {total_cost:,.2f}")

        if not expect_sample:
            return True

        checks = [
            ("billing rows", billing_rows == 40_000, "40,000"),
            ("usage rows", usage_rows == 90, "90"),
            ("duplicate ChargeId values", duplicate_ids == 0, "0"),
            (
                "total BilledCost",
                total_cost is not None
                and abs(Decimal(str(total_cost)) - EXPECTED_BILLED_COST)
                <= EXPECTED_COST_TOLERANCE,
                "about 31,933.88",
            ),
        ]
        print("Sample expectations:")
        for name, passed, expected in checks:
            print(f"  {name}: {'PASS' if passed else 'FAIL'} (expected {expected})")
        return all(passed for _, passed, _ in checks)
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        type=Path,
        default=ROOT / "data" / "warehouse" / "finops.duckdb",
        help="DuckDB database file",
    )
    parser.add_argument(
        "--expect-sample",
        action="store_true",
        help="Check the original sample dataset expectations",
    )
    args = parser.parse_args()
    if not validate(args.database, expect_sample=args.expect_sample):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
