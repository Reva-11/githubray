"""Load normalized billing Parquet and daily usage CSV into DuckDB."""

import argparse
import csv
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
USAGE_COLUMNS = [
    "UsageDate",
    "PremiumActiveUsers",
    "FreeActiveUsers",
    "TotalActiveUsers",
    "NewPremiumSignups",
]
def check_usage_headers(csv_path: Path) -> None:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        headers = next(csv.reader(source), [])
    missing = [column for column in USAGE_COLUMNS if column not in headers]
    if missing:
        raise ValueError(f"{csv_path} is missing required columns: {', '.join(missing)}")


def count_csv_rows(csv_path: Path) -> int:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        next(reader, None)
        return sum(1 for _ in reader)


def load_data(parquet_dir: Path, usage_csv: Path, database: Path) -> None:
    parquet_files = list(parquet_dir.rglob("*.parquet"))
    if not parquet_files:
        raise FileNotFoundError(f"No billing Parquet files found under {parquet_dir}")
    if not usage_csv.is_file():
        raise FileNotFoundError(f"Daily usage input not found: {usage_csv}")
    check_usage_headers(usage_csv)
    database.parent.mkdir(parents=True, exist_ok=True)

    connection = duckdb.connect(str(database))
    try:
        parquet_glob = (parquet_dir / "**" / "*.parquet").resolve().as_posix()
        parquet_count = connection.execute(
            "SELECT COUNT(*) FROM read_parquet(?, hive_partitioning = true)",
            [parquet_glob],
        ).fetchone()[0]
        usage_csv_count = count_csv_rows(usage_csv)
        connection.execute(
            """
            CREATE OR REPLACE TABLE focus_billing AS
            SELECT * FROM read_parquet(?, hive_partitioning = true)
            """,
            [parquet_glob],
        )
        connection.execute(
            """
            CREATE OR REPLACE TABLE daily_usage AS
            SELECT
                CAST(UsageDate AS DATE) AS UsageDate,
                CAST(PremiumActiveUsers AS BIGINT) AS PremiumActiveUsers,
                CAST(FreeActiveUsers AS BIGINT) AS FreeActiveUsers,
                CAST(TotalActiveUsers AS BIGINT) AS TotalActiveUsers,
                CAST(NewPremiumSignups AS BIGINT) AS NewPremiumSignups
            FROM read_csv_auto(?, header = true)
            """,
            [str(usage_csv.resolve())],
        )
        billing_count = connection.execute("SELECT COUNT(*) FROM focus_billing").fetchone()[0]
        usage_count = connection.execute("SELECT COUNT(*) FROM daily_usage").fetchone()[0]
        if billing_count != parquet_count:
            raise ValueError(
                f"Billing load count does not match Parquet: "
                f"Parquet has {parquet_count:,}, DuckDB has {billing_count:,}"
            )
        if usage_count != usage_csv_count:
            raise ValueError(
                f"Usage load count does not match CSV: "
                f"CSV has {usage_csv_count:,}, DuckDB has {usage_count:,}"
            )
    finally:
        connection.close()

    print(f"Loaded {billing_count:,} rows into focus_billing")
    print(f"Loaded {usage_count:,} rows into daily_usage")
    print(f"DuckDB warehouse: {database.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--parquet-dir",
        type=Path,
        default=ROOT / "data" / "parquet" / "focus_billing",
        help="Directory containing normalized billing Parquet",
    )
    parser.add_argument(
        "--usage-csv",
        type=Path,
        default=ROOT / "data" / "raw" / "business_usage_daily.csv",
        help="Daily business usage CSV",
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=ROOT / "data" / "warehouse" / "finops.duckdb",
        help="DuckDB database file",
    )
    args = parser.parse_args()
    load_data(args.parquet_dir, args.usage_csv, args.database)


if __name__ == "__main__":
    main()
