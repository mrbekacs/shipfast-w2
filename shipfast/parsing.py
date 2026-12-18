"""T1–T3: parsing helpers. Rules: TASKS.md and DATASET.md."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
import re
import math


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

        return Decimal(format(value, ".2f"))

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

    return result.copy_negate() if negative else result


def parse_datetime(value) -> dt.datetime | None:
    if value is None:
        return None

    if isinstance(value, int):
        value = str(value)

    if not isinstance(value, str):
        raise ValueError("Invalid datetime type")

    value = value.strip()

    if not value:
        return None

    tashkent = dt.timezone(dt.timedelta(hours=5))

    if re.fullmatch(r"[0-9]{9,11}", value):
        epoch = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
        result = epoch + dt.timedelta(seconds=int(value))
        return result.astimezone(tashkent).replace(tzinfo=None)

    match = re.fullmatch(r"(\S+)([ T])([0-9]{2}:[0-9]{2}(?::[0-9]{2})?)(Z|[+-][0-9]{2}:[0-9]{2})?", value)

    if not match:
        raise ValueError("Invalid datetime format")

    date_part, separator, time_part, offset = match.groups()

    if separator == "T" and "-" not in date_part:
        raise ValueError("Invalid datetime separator")

    day = parse_date(date_part)

    fmt = "%H:%M:%S" if len(time_part) == 8 else "%H:%M"

    if offset:
        fmt += "%z"
        time_part += offset

    parsed_time = dt.datetime.strptime(time_part, fmt)

    result = dt.datetime.combine(day, parsed_time.timetz())

    if result.tzinfo is not None:
        result = result.astimezone(tashkent).replace(tzinfo=None)

    return result


def parse_date(value) -> dt.date | None:
    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError("Invalid date type")

    value = value.strip()

    if not value:
        return None

    formats = [
        (r"[0-9]{4}-[0-9]{2}-[0-9]{2}", "%Y-%m-%d"),
        (r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}", "%d.%m.%Y"),
        (r"[0-9]{2}/[0-9]{2}/[0-9]{4}", "%m/%d/%Y")
    ]

    for pattern, fmt in formats:
        if re.fullmatch(pattern, value):
            return dt.datetime.strptime(value, fmt).date()

    raise ValueError("Invalid date format")


def parse_weight(value) -> float | None:
    if value is None:
        return None

    value = str(value).strip().lower()

    if not value:
        return None

    match = re.fullmatch(r"([+-]?[0-9]+(?:[.,][0-9]+)?)\s*(kg|g)?", value)

    if not match:
        raise ValueError("Invalid weight")

    number, unit = match.groups()

    weight = float(number.replace(",", "."))

    if not math.isfinite(weight):
        raise ValueError("Invalid weight")

    if unit == "g":
        weight /= 1000

    return round(weight, 3)


def normalize_phone(value) -> str | None:
    if value is None:
        return None

    digits = re.sub(r"[^0-9]", "", str(value))

    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits

    if len(digits) == 9:
        return "+998" + digits

    if len(digits) == 10 and digits.startswith("8"):
        return "+998" + digits[1:]

    return None
