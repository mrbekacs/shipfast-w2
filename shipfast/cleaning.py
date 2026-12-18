"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight  # noqa: F401

CLEAN_COLUMNS = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
                 "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]


def load_reference(data_dir) -> tuple[list[dict], dict]:
    """Given: returns (carriers, cities) from carriers.json and cities.json."""
    d = pathlib.Path(data_dir)
    carriers = json.loads((d / "carriers.json").read_text(encoding="utf-8"))["carriers"]
    cities = json.loads((d / "cities.json").read_text(encoding="utf-8"))
    return carriers, cities


def read_shipments(path) -> pd.DataFrame:
    """Given: every column as a string, empty cells as "" (not NaN)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def clean_shipments(raw: pd.DataFrame, carriers: list[dict], cities: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = raw.copy().reset_index(drop=True)
    rows["row"] = rows.index+1
    rows["shipment_id"] = rows["shipment_id"].str.strip()

    missing = rows["shipment_id"].eq("")

    rejects = rows.loc[missing, ["row", "shipment_id"]].assign(reason="MISSING_ID").to_dict("records")

    rows = rows.loc[~missing].copy()

    rows["updated_at"] = pd.to_datetime(rows["updated_at"], format="%Y-%m-%d %H:%M:%S")
    rows = rows.sort_values(["updated_at", "row"])
    rows = rows.drop_duplicates(subset="shipment_id", keep="last")

    carrier_codes = set()

    for carrier in carriers:
        code = carrier["code"].strip().upper()
        carrier_codes.add(code)

    city_lookup = {}

    for canonical, aliases in cities.items():
        city_lookup[canonical.strip().casefold()] = canonical

        for alias in aliases:
            city_lookup[alias.strip().casefold()] = canonical

    valid_statuses = {
        "created",
        "in_transit",
        "delivered",
        "cancelled",
        "lost"
        }

    clean_records = []

    for row in rows.to_dict("records"):
        try:
            reason = "BAD_DATE"
            created_at = parse_datetime(row["created_at"])
            promised_date = parse_date(row["promised_date"])

            if created_at is None:
                raise ValueError

            reason = "BAD_WEIGHT"
            weight = parse_weight(row["weight_kg"])
            if weight is None or weight <= 0:
                raise ValueError

            reason = "BAD_COST"
            cost = parse_amount(row["cost"])

            if cost is None or cost <=0:
                raise ValueError

            reason = "UNKNOWN_CARRIER"
            carrier_code = row["carrier_code"].strip().upper()

            if carrier_code not in carrier_codes:
                raise ValueError

            reason = "UNKNOWN_CITY"
            origin = city_lookup.get(row["origin_city"].strip().casefold())
            dest = city_lookup.get(row["dest_city"].strip().casefold())

            if origin is None or dest is None:
                raise ValueError

            reason = "BAD_STATUS"
            status = row["status"].strip().lower()
            status = status.replace("-", "_").replace(" ", "_")

            if status == "canceled":
                status = "cancelled"

            if status not in valid_statuses:
                raise ValueError

        except ValueError:
            rejects.append({
                "row": row["row"],
                "shipment_id": row["shipment_id"],
                "reason": reason
            })
            continue

        clean_records.append({
        "shipment_id": row["shipment_id"],
        "customer_phone": normalize_phone(row["customer_phone"]),
        "carrier_code": carrier_code,
        "origin_city": origin,
        "dest_city": dest,
        "created_at": created_at,
        "promised_date": promised_date,
        "weight_kg": weight,
        "cost": cost,
        "currency": row["currency"].strip().upper(),
        "status": status,
        "updated_at": row["updated_at"]
        })

    clean = pd.DataFrame(clean_records, columns=CLEAN_COLUMNS)
    clean = clean.sort_values("shipment_id").reset_index(drop=True)

    rejected = pd.DataFrame(
        rejects,
        columns=["row", "shipment_id", "reason"]
    )

    rejected = rejected.sort_values("row").reset_index(drop=True)

    return clean, rejected


