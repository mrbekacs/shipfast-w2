"""T10: the pipeline.

    python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
from __future__ import annotations

import argparse
import sys
import json
from pathlib import Path

import pandas as pd

from .cleaning import read_shipments, load_reference, clean_shipments
from .events import read_events, delivery_metrics
from .api import ApiClient
from .report import carrier_report
from .load import load_shipments

def format_number(value, decimals):
    if pd.isna(value):
        return ""

    return f"{value:.{decimals}f}"

def format_date(value, pattern):
    if pd.isna(value):
        return ""

    return value.strftime(pattern)

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)
    data_dir = Path(a.data)
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # reading and cleaning shipments
    carriers, cities = load_reference(data_dir)
    raw = read_shipments(data_dir / "shipments.csv")
    clean, rejects = clean_shipments(raw, carriers, cities)

    # reading events and calculating delivery metrics
    events, stats = read_events(data_dir / "events")
    metrics = delivery_metrics(clean, events)

    # generating carrier report and downloading customers
    client = ApiClient(a.api_url, a.api_key)

    report = carrier_report(
        clean, metrics, carriers, client.get_rate
    )

    customers = client.get_all_customers()

    # optional database loading
    if a.dsn:
        load_shipments(clean, a.dsn)

    # format and export clean shipments
    clean_output = clean.copy()

    for column in ["created_at", "updated_at"]:
        clean_output[column] = clean_output[column].map(
            lambda value: format_date(value, "%Y-%m-%d %H:%M:%S")
        )

    clean_output["promised_date"] = clean_output["promised_date"].map(
        lambda value: format_date(value, "%Y-%m-%d")
    )

    clean_output["weight_kg"] = clean_output["weight_kg"].map(
        lambda value: format_number(value, 3)
    )

    clean_output["cost"] = clean_output["cost"].map(
        lambda value: format_number(value, 2)
    )

    clean_output.to_csv(
        out_dir / "clean_shipments.csv", index=False
    )

    # export rejected shipments
    rejects.to_csv(out_dir / "rejects.csv", index=False)

    # format and export delivery metrics
    metrics_output = metrics.copy()

    metrics_output["delivered_at"] = metrics_output["delivered_at"].map(
        lambda value: format_date(value, "%Y-%m-%d %H:%M:%S")
    )

    metrics_output["transit_hours"] = metrics_output["transit_hours"].map(
        lambda value: format_number(value, 2)
    )

    metrics_output["on_time"] = metrics_output["on_time"].map(
        lambda value: "" if pd.isna(value) else str(value).lower()
    )

    metrics_output.to_csv(
        out_dir / "delivery_metrics.csv", index=False
    )

    # format and export carrier report
    report_output = report.copy()

    report_output["on_time_rate"] = report_output["on_time_rate"].map(
        lambda value: format_number(value, 4)
    )

    for column in ["avg_transit_hours", "revenue_usd"]:
        report_output[column] = report_output[column].map(
            lambda value: format_number(value, 2)
        )

    report_output.to_csv(
        out_dir / "carrier_report.csv", index=False
    )

    # generating pipeline summary
    rejects_by_reason = {}

    for reason, count in rejects["reason"].value_counts().items():
        rejects_by_reason[reason] = int(count)

    summary = {
        "rows_read": len(raw),
        "clean": len(clean),
        "rejected": len(rejects),
        "rejects_by_reason": rejects_by_reason,
        "events": stats,
        "customers": len(customers)
    }

    with (out_dir / "summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=4)

    return 0


if __name__ == "__main__":
    sys.exit(main())
