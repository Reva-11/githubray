"""Stream the raw billing CSV into typed, month-partitioned Parquet files."""

import argparse
import csv
import os
import shutil
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pyarrow.parquet as pq
import yaml


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_COLUMNS = [
    "ChargeId",
    "ProviderName",
    "BillingAccountId",
    "SubAccountId",
    "SubAccountName",
    "ServiceName",
    "ServiceCategory",
    "ChargePeriodStart",
    "ConsumedQuantity",
    "BilledCost",
    "EffectiveCost",
    "BillingCurrency",
    "ChargeCategory",
]
CONFIG_PATH = ROOT / "config" / "focus_mapping.yaml"
STRING_COLUMNS = {
    name: pa.string()
    for name in REQUIRED_COLUMNS
    if name not in {"ChargePeriodStart", "ConsumedQuantity", "BilledCost", "EffectiveCost"}
}
COLUMN_TYPES = {
    **STRING_COLUMNS,
    "ChargePeriodStart": pa.timestamp("us"),
    "ConsumedQuantity": pa.decimal128(38, 12),
    "BilledCost": pa.decimal128(38, 12),
    "EffectiveCost": pa.decimal128(38, 12),
}


def check_headers(csv_path: Path) -> None:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        headers = next(csv.reader(source), [])
    missing = [column for column in REQUIRED_COLUMNS if column not in headers]
    if missing:
        raise ValueError(f"{csv_path} is missing required columns: {', '.join(missing)}")


def load_mapping(config_path: Path = CONFIG_PATH) -> dict:
    with config_path.open("r", encoding="utf-8") as source:
        return yaml.safe_load(source)


def count_csv_rows(csv_path: Path) -> int:
    """Count CSV data records, excluding its header, without loading the file."""
    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        next(reader, None)
        return sum(1 for _ in reader)


def normalize_table(table: pa.Table, mapping: dict) -> pa.Table:
    """Add FOCUS fields and normalization flags without changing raw identifiers."""
    number_rows = table.num_rows
    service_categories = table["ServiceCategory"].to_pylist()
    service_names = table["ServiceName"].to_pylist()
    category_map = mapping["service_category_map"]
    service_map = mapping["service_map"]

    normalized_categories = [
        category_map.get(category, category) for category in service_categories
    ]
    unmapped_services = [
        service not in service_map for service in service_names
    ]
    derived_categories = [
        category in category_map and category_map[category] != category
        for category in service_categories
    ]

    charge_categories = table["ChargeCategory"].to_pylist()
    billed_costs = table["BilledCost"].to_pylist()
    starts = table["ChargePeriodStart"].to_pylist()
    period = mapping["billing_period"]
    period_start = date.fromisoformat(period["start"])
    period_end_exclusive = date.fromisoformat(period["end"]) + timedelta(days=1)

    corrections = [
        cost is not None and cost < 0 or category == "Credit"
        for cost, category in zip(billed_costs, charge_categories)
    ]
    zero_cost = [cost is not None and cost == 0 for cost in billed_costs]
    out_of_period = []
    for start in starts:
        if start is None:
            out_of_period.append(True)
            continue
        charge_date = start.date() if isinstance(start, datetime) else start
        out_of_period.append(
            charge_date < period_start or charge_date >= period_end_exclusive
        )

    table = table.set_column(
        table.schema.get_field_index("ServiceCategory"),
        "ServiceCategory",
        pa.array(normalized_categories, type=pa.string()),
    )
    billing_accounts = [
        value if value is not None and str(value).strip() else None
        for value in table["BillingAccountId"].to_pylist()
    ]
    subaccount_names = [
        value if value is not None and str(value).strip() else None
        for value in table["SubAccountName"].to_pylist()
    ]
    table = table.set_column(
        table.schema.get_field_index("BillingAccountId"),
        "BillingAccountId",
        pa.array(billing_accounts, type=pa.string()),
    )
    table = table.set_column(
        table.schema.get_field_index("SubAccountName"),
        "SubAccountName",
        pa.array(subaccount_names, type=pa.string()),
    )
    table = table.append_column("ChargePeriodEnd", pa.nulls(number_rows, type=pa.timestamp("us")))
    table = table.append_column(
        "ChargeClass",
        pa.array(["Correction" if correction else "Regular" for correction in corrections], type=pa.string()),
    )
    table = table.append_column("ResourceId", pa.nulls(number_rows, type=pa.string()))
    table = table.append_column("Tags", pa.nulls(number_rows, type=pa.string()))
    table = table.append_column("is_correction", pa.array(corrections, type=pa.bool_()))
    table = table.append_column("is_zero_cost", pa.array(zero_cost, type=pa.bool_()))
    table = table.append_column("is_unmapped_service", pa.array(unmapped_services, type=pa.bool_()))
    table = table.append_column("is_out_of_period", pa.array(out_of_period, type=pa.bool_()))
    table = table.append_column("is_service_category_derived", pa.array(derived_categories, type=pa.bool_()))
    return table


def replace_output(staged: Path, output: Path) -> None:
    """Replace only the pipeline-owned output directory after a successful run."""
    backup = output.with_name(output.name + ".previous")
    if backup.exists():
        shutil.rmtree(backup)
    if output.exists():
        os.replace(output, backup)
    try:
        os.replace(staged, output)
    except OSError:
        if backup.exists() and not output.exists():
            os.replace(backup, output)
        raise
    if backup.exists():
        shutil.rmtree(backup)


def normalize(csv_path: Path, output: Path, config_path: Path = CONFIG_PATH) -> int:
    if not csv_path.is_file():
        raise FileNotFoundError(f"Billing input not found: {csv_path}")
    check_headers(csv_path)
    input_rows = count_csv_rows(csv_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    staged = Path(tempfile.mkdtemp(prefix=".focus_billing-", dir=output.parent))
    part_numbers = {}
    row_count = 0
    mapping = load_mapping(config_path)

    try:
        reader = pacsv.open_csv(
            csv_path,
            convert_options=pacsv.ConvertOptions(column_types=COLUMN_TYPES),
        )
        for batch in reader:
            table = pa.Table.from_batches([batch]).select(REQUIRED_COLUMNS)
            table = normalize_table(table, mapping)
            months = pc.strftime(table["ChargePeriodStart"], format="%Y-%m")
            if months.null_count:
                raise ValueError("ChargePeriodStart contains null values; rows cannot be partitioned.")
            table = table.append_column("ChargePeriodMonth", months)

            for month in dict.fromkeys(months.to_pylist()):
                month_rows = table.filter(pc.equal(table["ChargePeriodMonth"], month))
                partition = staged / f"ChargePeriodMonth={month}"
                partition.mkdir(parents=True, exist_ok=True)
                part_number = part_numbers.get(month, 0)
                pq.write_table(
                    month_rows.drop(["ChargePeriodMonth"]),
                    partition / f"part-{part_number:05d}.parquet",
                    compression="snappy",
                )
                part_numbers[month] = part_number + 1
                row_count += month_rows.num_rows

        parquet_rows = sum(
            pq.ParquetFile(file_path).metadata.num_rows
            for file_path in staged.rglob("*.parquet")
        )
        if parquet_rows != input_rows:
            raise ValueError(
                f"Parquet row count does not match input CSV: "
                f"input has {input_rows:,}, Parquet has {parquet_rows:,}"
            )
        replace_output(staged, output)
    finally:
        if staged.exists():
            shutil.rmtree(staged)

    return parquet_rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "data" / "raw" / "cloud_billing_focus.csv",
        help="Raw FOCUS-like billing CSV",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "data" / "parquet" / "focus_billing",
        help="Destination directory for month-partitioned Parquet",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=CONFIG_PATH,
        help="FOCUS mapping and billing-period config",
    )
    args = parser.parse_args()
    rows = normalize(args.input, args.output, args.config)
    print(f"Normalized {rows:,} billing rows to {args.output.resolve()}")


if __name__ == "__main__":
    main()
