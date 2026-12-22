import argparse
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)

START = pd.Timestamp("2026-09-01")
DAYS = 120

AWS_ACCOUNTS = ["111111111111", "222222222222", "333333333333"]
AWS_SERVICES = {
    "AmazonEC2": ["BoxUsage:m5.large", "BoxUsage:c5.xlarge", "EBS:VolumeUsage"],
    "AmazonS3": ["TimedStorage-ByteHrs", "Requests-Tier1"],
    "AmazonRDS": ["InstanceUsage:db.m5.large", "StorageUsage"],
    "AWSLambda": ["Request", "Lambda-GB-Second"],
}
AWS_REGIONS = ["us-east-1", "eu-west-1", "ap-south-1"]

AZURE_SUBS = ["sub-aaaa-0001", "sub-bbbb-0002"]
AZURE_SERVICES = {
    "Virtual Machines": ["D2s v3", "E4s v3"],
    "Storage": ["Hot LRS Data Stored", "Write Operations"],
    "Azure SQL Database": ["vCore", "Data Stored"],
    "Functions": ["Execution Time", "Total Executions"],
}
AZURE_REGIONS = ["East US", "West Europe", "Central India"]


def random_dates(n):
    day = rng.integers(0, DAYS, n)
    hour = rng.integers(0, 24, n)
    return START + pd.to_timedelta(day, unit="D") + pd.to_timedelta(hour, unit="h")


def make_aws(n):
    products = rng.choice(list(AWS_SERVICES), n)
    usage_types = [rng.choice(AWS_SERVICES[p]) for p in products] if n <= 200_000 else \
        pd.Series(products).map(lambda p: AWS_SERVICES[p][0]).values
    usage_start = random_dates(n)
    cost = rng.gamma(2.0, 1.5, n).round(4)
    df = pd.DataFrame({
        "identity/LineItemId": np.arange(n).astype(str),
        "bill/BillingPeriodStartDate": usage_start.to_period("M").to_timestamp(),
        "lineItem/UsageStartDate": usage_start,
        "lineItem/UsageEndDate": usage_start + pd.Timedelta(hours=1),
        "lineItem/UsageAccountId": rng.choice(AWS_ACCOUNTS, n),
        "lineItem/ProductCode": products,
        "lineItem/UsageType": usage_types,
        "lineItem/UsageAmount": rng.gamma(2.0, 3.0, n).round(4),
        "lineItem/UnblendedCost": cost,
        "lineItem/CurrencyCode": "USD",
        "product/region": rng.choice(AWS_REGIONS, n),
    })
    # injected anomaly: EC2 cost x6 for 3 days in December
    spike = (df["lineItem/ProductCode"] == "AmazonEC2") & \
            (df["lineItem/UsageStartDate"].between("2026-12-10", "2026-12-12 23:59"))
    df.loc[spike, "lineItem/UnblendedCost"] *= 6
    return df


def make_azure(n):
    services = rng.choice(list(AZURE_SERVICES), n)
    meters = [rng.choice(AZURE_SERVICES[s]) for s in services] if n <= 200_000 else \
        pd.Series(services).map(lambda s: AZURE_SERVICES[s][0]).values
    usage = random_dates(n)
    return pd.DataFrame({
        "Date": usage.normalize(),
        "SubscriptionId": rng.choice(AZURE_SUBS, n),
        "ServiceName": services,
        "MeterName": meters,
        "ResourceLocation": rng.choice(AZURE_REGIONS, n),
        "Quantity": rng.gamma(2.0, 3.0, n).round(4),
        "CostInBillingCurrency": rng.gamma(2.0, 1.4, n).round(4),
        "BillingCurrency": "USD",
    })


def make_dau():
    dates = pd.date_range(START, periods=DAYS)
    base = 5000 + np.arange(DAYS) * 12
    premium = (base * 0.18 + rng.normal(0, 40, DAYS)).astype(int)
    return pd.DataFrame({
        "date": dates,
        "daily_active_users": (base + rng.normal(0, 150, DAYS)).astype(int),
        "premium_users": premium,
    })


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=100_000, help="rows per cloud")
    ap.add_argument("--out", default="data/raw")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    aws = make_aws(args.rows)
    azure = make_azure(args.rows)
    dau = make_dau()

    aws.to_parquet(out / "aws_cur_mock.parquet", index=False)
    azure.to_parquet(out / "azure_billing_mock.parquet", index=False)
    dau.to_csv(out / "daily_active_users.csv", index=False)

    print(f"AWS rows:   {len(aws):,}")
    print(f"Azure rows: {len(azure):,}")
    print(f"DAU rows:   {len(dau):,}")
    print(f"Files written to {out.resolve()}")


if __name__ == "__main__":
    main()