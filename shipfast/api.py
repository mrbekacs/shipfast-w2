"""T7: client for the ShipFast partner API (mock_api/server.py)."""
from __future__ import annotations

import datetime as dt
import time

import requests  # noqa: F401


class ApiError(Exception):
    """Raised for API failures. `status` is the HTTP status code, or None for a timeout/connection error."""

    def __init__(self, status, message=""):
        super().__init__(f"API error {status}: {message}")
        self.status = status


class ApiClient:
    def __init__(self, base_url, api_key, timeout=2.0, max_retries=4, backoff=0.5, sleep=time.sleep):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep

        self.rates_cache = {}

    def get_json(self, path, params=None):
        url = self.base_url + path
        headers = {"X-API-Key": self.api_key}

        retry_statuses = {429, 500, 502, 503, 504}

        for attempt in range(self.max_retries + 1):
            response = None
            status = None

            try:
                response = requests.get(
                    url,
                    headers=headers,
                    params=params,
                    timeout=self.timeout
                )

            except (requests.exceptions.Timeout,
                    requests.exceptions.ConnectionError):
                pass

            if response is not None:
                status = response.status_code

                if status == 200:
                    return response.json()

                if status not in retry_statuses:
                    raise ApiError(status)

            if attempt == self.max_retries:
                raise ApiError(status)

            delay = self.backoff * 2 ** attempt

            if response is not None:
                retry_after = response.headers.get("Retry-After")

                if retry_after is not None:
                    delay = float(retry_after)

            self.sleep(delay)

    def get_rates(self, day: dt.date) -> dict:
        if day in self.rates_cache:
            return self.rates_cache[day]

        for offset in range(8):
            current_day = day - dt.timedelta(days=offset)

            try:
                result = self.get_json(
                    "/rates",
                    params={"date": current_day.isoformat()}
                )

            except ApiError as error:
                if error.status != 404:
                    raise

                continue

            rates = result["rates"]

            self.rates_cache[day] = rates
            self.rates_cache[current_day] = rates

            return rates

        raise ApiError(404, "No rates found within 7 days")

    def get_rate(self, day: dt.date, currency: str) -> float:
        currency = currency.strip().upper()

        if currency == "USD":
            return 1.0

        rates = self.get_rates(day)

        return float(rates[currency])

    def get_all_customers(self) -> list:
        customers = []
        page = 1

        while page is not None:
            result = self.get_json(
                "/customers",
                params={"page": page}
            )

            customers.extend(result["items"])
            page = result["next_page"]

        return customers
