"""T1–T3: parsing helpers. Rules: TASKS.md and DATASET.md."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
import re


def parse_amount(value) -> Decimal | None:
    if value is None:
        return None

    if isinstance(value, str):
        value = value.strip()

        if value.lower() in ("", "-", "n/a", "na", "null", "none"):
            return None

        value = re.sub(r"\s|\$|so'm|som|UZS|USD|KZT","", value, flags=re.IGNORECASE)

    elif isinstance(value, Decimal):
        if not value.is_finite() or value.as_tuple().exponent < -2:
            raise ValueError("Invalid amount")

        return value.quantize(Decimal("0.01"))

    elif isinstance(value, int) and not isinstance(value, bool):
        value = str(value)

    else:
        raise ValueError("Invalid amount type")

    negative = value.startswith("-")

    if negative:
        value = value[1:]

    decimal_sep = None
    thousands_sep = None

    if "." in value and "," in value:
        if value.rfind(".") > value.rfind(","):
            decimal_sep = "."
            thousands_sep = ","
        else:
            decimal_sep = ","
            thousands_sep = "."

    elif "." in value or "," in value:
        sep = "." if "." in value else ","

        if value.count(sep) == 1 and len(value.split(sep)[1]) in (1,2):
            decimal_sep = sep
        else:
            thousands_sep = sep

    if decimal_sep:
        if value.count(decimal_sep) != 1:
            raise ValueError("Invalid decimal separator")

        whole, fraction = value.split(decimal_sep)

        if not re.fullmatch(r"[0-9]{1,2}", fraction):
            raise ValueError("Invalid decimal part")

    else:
        whole = value
        fraction = "00"

    if thousands_sep:
        groups = whole.split(thousands_sep)

        if not re.fullmatch(r"[0-9]{1,3}", groups[0]):
            raise ValueError("Invalid thousands grouping")

        for group in groups[1:]:
            if not re.fullmatch(r"[0-9]{3}", group):
                raise ValueError("Invalid thousands grouping")

        whole = "".join(groups)

    if not re.fullmatch(r"[0-9]+", whole):
        raise ValueError("Invalid Amount")

    result = Decimal(whole + "." + fraction.ljust(2, "0"))

    return -result if negative else result


def parse_datetime(value) -> dt.datetime | None:
    """T2. Any supported timestamp -> NAIVE datetime in Tashkent local time (UTC+5). None if empty."""
    raise NotImplementedError


def parse_date(value) -> dt.date | None:
    """T2. YYYY-MM-DD, DD.MM.YYYY or MM/DD/YYYY -> date. None if empty."""
    raise NotImplementedError


def parse_weight(value) -> float | None:
    """T3. '1.5', '1,5', '2.25 kg', '1500g' -> kilograms rounded to 3 decimals. None if empty."""
    raise NotImplementedError


def normalize_phone(value) -> str | None:
    """T3. Any Uzbek phone spelling -> '+998XXXXXXXXX', or None if it isn't a valid Uzbek number."""
    raise NotImplementedError
