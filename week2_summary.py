"""Export Week 2 monthly, top-service, and anomaly summaries."""

import csv
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "warehouse" / "finops.duckdb"
REPORTS = ROOT / "reports"


def write_csv(filename: str, columns: list[str], rows: list[tuple]) -> None:
    with (REPORTS / filename).open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(columns)
        writer.writerows(rows)


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(DATABASE), read_only=True)
    try:
        monthly = connection.execute(
            """
            with monthly as (
                select
                    strftime(ChargePeriodStart, '%Y-%m') as Month,
                    ProviderName,
                    ServiceCategory,
                    round(sum(BilledCost), 2) as BilledCost
                from focus_billing
                group by 1, 2, 3
            ),
            with_change as (
                select *,
                    lag(BilledCost) over (
                        partition by ProviderName, ServiceCategory
                        order by Month
                    ) as PreviousMonthCost
                from monthly
            )
            select
                Month,
                ProviderName,
                ServiceCategory,
                BilledCost,
                PreviousMonthCost,
                round(
                    case
                        when PreviousMonthCost is null or PreviousMonthCost = 0 then null
                        else (BilledCost - PreviousMonthCost) / PreviousMonthCost
                    end,
                    6
                ) as MonthOverMonthChange
            from with_change
            order by Month, ProviderName, ServiceCategory
            """
        ).fetchall()
        write_csv(
            "week2_summary.csv",
            [
                "Month",
                "ProviderName",
                "ServiceCategory",
                "BilledCost",
                "PreviousMonthCost",
                "MonthOverMonthChange",
            ],
            monthly,
        )

        top_services = connection.execute(
            """
            with latest as (
                select max(strftime(ChargePeriodStart, '%Y-%m')) as Month
                from focus_billing
            ),
            ranked as (
                select
                    strftime(b.ChargePeriodStart, '%Y-%m') as Month,
                    b.ProviderName,
                    b.ServiceName,
                    round(sum(b.BilledCost), 2) as BilledCost,
                    row_number() over (
                        partition by b.ProviderName
                        order by sum(b.BilledCost) desc
                    ) as CostRank
                from focus_billing b
                cross join latest l
                where strftime(b.ChargePeriodStart, '%Y-%m') = l.Month
                group by 1, 2, 3
            )
            select Month, ProviderName, ServiceName, BilledCost, CostRank
            from ranked
            where CostRank <= 10
            order by ProviderName, CostRank
            """
        ).fetchall()
        write_csv(
            "week2_summary_top10.csv",
            ["Month", "ProviderName", "ServiceName", "BilledCost", "CostRank"],
            top_services,
        )

        anomalies = connection.execute(
            """
            with daily as (
                select
                    cast(ChargePeriodStart as date) as Day,
                    ProviderName,
                    sum(BilledCost) as BilledCost
                from focus_billing
                group by 1, 2
            ),
            stats as (
                select
                    Day,
                    ProviderName,
                    BilledCost,
                    avg(BilledCost) over (
                        partition by ProviderName
                        order by Day
                        range between interval 14 days preceding and interval 1 day preceding
                    ) as Trailing14DayMean,
                    stddev_pop(BilledCost) over (
                        partition by ProviderName
                        order by Day
                        range between interval 14 days preceding and interval 1 day preceding
                    ) as Trailing14DayStdDev
                from daily
            )
            select
                Day,
                ProviderName,
                round(BilledCost, 6) as BilledCost,
                round(Trailing14DayMean, 6) as Trailing14DayMean,
                round(Trailing14DayStdDev, 6) as Trailing14DayStdDev,
                round(Trailing14DayMean + 3 * coalesce(Trailing14DayStdDev, 0), 6) as Threshold,
                'Statistical outlier; not a confirmed spend problem' as Interpretation
            from stats
            where Trailing14DayStdDev is not null
              and BilledCost > Trailing14DayMean + 3 * Trailing14DayStdDev
            order by Day, ProviderName
            """
        ).fetchall()
        write_csv(
            "week2_anomalies.csv",
            [
                "Day",
                "ProviderName",
                "BilledCost",
                "Trailing14DayMean",
                "Trailing14DayStdDev",
                "Threshold",
                "Interpretation",
            ],
            anomalies,
        )
        print(
            f"Week 2 summaries: {len(monthly)} monthly rows, "
            f"{len(top_services)} top-service rows, {len(anomalies)} anomalies"
        )
    finally:
        connection.close()


if __name__ == "__main__":
    main()
