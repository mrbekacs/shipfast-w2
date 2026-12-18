"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations

import pandas as pd
import json
from pathlib import Path
from .parsing import parse_datetime


def read_events(folder) -> tuple[pd.DataFrame, dict]:
    records = []
    seen_ids = set()

    stats = {
        "files": 0,
        "lines": 0,
        "bad_lines": 0,
        "duplicates": 0,
        "events": 0
    }

    files = sorted(Path(folder).glob("*.jsonl"))

    for file in files:
        if not file.is_file():
            continue

        stats["files"] += 1

        with file.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()

                if not line:
                    continue

                stats["lines"] += 1

                try:
                    event = json.loads(line)

                except json.JSONDecodeError:
                    stats["bad_lines"] += 1
                    continue

                if not isinstance(event, dict):
                    stats["bad_lines"] += 1
                    continue

                required_fields = ["event_id", "shipment_id", "type", "ts"]
                valid = True

                for field in required_fields:
                    value = event.get(field)
                    if not isinstance(value, str) or not value.strip():
                        valid = False
                        break
                if not valid:
                    stats["bad_lines"] += 1
                    continue

                try:
                    timestamp = parse_datetime(event["ts"])

                    if timestamp is None:
                        raise ValueError
                except ValueError:
                    stats["bad_lines"] += 1
                    continue

                event_id = event["event_id"]

                if event_id in seen_ids:
                    stats["duplicates"] += 1
                    continue

                seen_ids.add(event_id)
                records.append({
                    "event_id": event_id,
                    "shipment_id": event["shipment_id"],
                    "type": event["type"],
                    "ts": timestamp
                })

    events = pd.DataFrame(
        records,
        columns=["event_id", "shipment_id", "type", "ts"]
    )

    events = events.sort_values(["ts", "event_id"]).reset_index(drop=True)

    stats["events"] = len(events)

    return events, stats


def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    delivered = events.loc[
        events["type"] == "delivered",
        ["shipment_id", "ts"]
    ].copy()

    candidates = delivered.merge(
        clean[["shipment_id", "created_at", "status"]],
        on="shipment_id",
        how="inner"
    )

    candidates = candidates.loc[
        (candidates["status"] != "cancelled") &
        (candidates["ts"] >= candidates["created_at"])
    ]

    first_delivery = candidates.groupby(
        "shipment_id", as_index=False
    )["ts"].min()

    first_delivery = first_delivery.rename(
        columns={"ts": "delivered_at"}
    )

    metrics = clean[
        ["shipment_id", "created_at", "promised_date"]
    ].merge(
        first_delivery,
        on="shipment_id",
        how="left"
    )

    transit_hours = []
    on_time = []

    for row in metrics.to_dict("records"):
        delivered_at = row["delivered_at"]
        created_at = row["created_at"]
        promised_date = row["promised_date"]

        if pd.isna(delivered_at):
            transit_hours.append(None)
            on_time.append(None)
            continue

        duration = delivered_at - created_at
        hours = duration.total_seconds() / 3600

        transit_hours.append(round(hours, 2))

        if pd.isna(promised_date):
            on_time.append(None)
        else:
            on_time.append(
                delivered_at.date() <= pd.Timestamp(promised_date).date()
            )

    metrics["transit_hours"] = pd.Series(transit_hours, dtype=object)
    metrics["on_time"] = pd.Series(on_time, dtype=object)

    metrics["delivered_at"] = metrics["delivered_at"].astype(object)
    metrics["delivered_at"] = metrics["delivered_at"].where(
        metrics["delivered_at"].notna(), None
    )

    metrics = metrics[
        ["shipment_id", "delivered_at", "transit_hours", "on_time"]
    ]

    return metrics.sort_values("shipment_id").reset_index(drop=True)
