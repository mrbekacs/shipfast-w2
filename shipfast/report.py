"""T8: carrier report."""
from __future__ import annotations

import pandas as pd

REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]


def carrier_report(clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate) -> pd.DataFrame:

    merged = clean.merge(metrics, on="shipment_id", how="left")
    merged = merged.loc[merged["status"] != "cancelled"]

    records = []

    for carrier in carriers:
        code = carrier["code"].strip().upper()
        group = merged.loc[merged["carrier_code"] == code]

        delivered = group.loc[group["delivered_at"].notna()]

        on_time_values = group["on_time"].dropna()
        transit_values = delivered["transit_hours"].dropna()

        on_time_rate = None
        avg_transit_hours = None

        if not on_time_values.empty:
            on_time_rate = round(float(on_time_values.mean()), 4)

        if not transit_values.empty:
            avg_transit_hours = round(float(transit_values.mean()), 2)

        revenue = 0.0

        for row in group.to_dict("records"):
            day = row["created_at"].date()
            rate = get_rate(day, row["currency"])
            revenue += float(row["cost"]) / rate

        records.append({
            "carrier_code": code,
            "carrier_name": carrier["name"],
            "shipments": len(group),
            "delivered": len(delivered),
            "on_time_rate": on_time_rate,
            "avg_transit_hours": avg_transit_hours,
            "revenue_usd": round(revenue, 2)
        })

    report = pd.DataFrame(records, columns=REPORT_COLUMNS)

    for column in ["on_time_rate", "avg_transit_hours"]:
        report[column] = report[column].astype(object)
        report[column] = report[column].where(
            report[column].notna(), None
        )

    return report.sort_values("carrier_code").reset_index(drop=True)
