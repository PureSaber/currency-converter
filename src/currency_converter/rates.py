"""Exchange rate providers.

Provides a pluggable RateProvider interface supporting live HTTP APIs,
static YAML tables, and optional forex-python integration.
"""

import json
import os
from abc import ABC, abstractmethod
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request

from currency_converter.config import AppConfig, RatesConfig
from currency_converter.exceptions import ConfigError, RateNotAvailableError


def _parse_rate_value(raw: Any, src: str, dst: str) -> Decimal:
    if isinstance(raw, bool):
        raise RateNotAvailableError(src, dst, f"invalid rate value: {raw!r}")
    try:
        rate = raw if isinstance(raw, Decimal) else Decimal(str(raw))
    except InvalidOperation as exc:
        raise RateNotAvailableError(src, dst, f"invalid rate value: {raw!r}") from exc
    if not rate.is_finite() or rate <= 0:
        raise RateNotAvailableError(src, dst, f"non-positive or non-finite rate: {raw!r}")
    return rate


class RateProvider(ABC):
    """Abstract interface for fetching exchange rates."""

    @abstractmethod
    def get_rate(self, from_currency: str, to_currency: str) -> Decimal:
        """
        Return the rate to multiply *from_currency* amount to get *to_currency*.

        Example: get_rate("USD", "EUR") -> Decimal("0.92") means 100 USD * 0.92 = 92 EUR.
        """


class StaticRateProvider(RateProvider):
    """Rates loaded from config static_rates table (offline / testing).

    Each entry represents how many units of that currency equal 1 unit of *base_currency*.
    """

    def __init__(self, rates_config: RatesConfig, base_currency: str) -> None:
        self._rates = rates_config.static_rates
        self._base = base_currency.strip().upper()
        if self._base not in self._rates:
            raise ConfigError(
                f"Base currency '{self._base}' must be present in 'rates.static_rates'"
            )

    def get_rate(self, from_currency: str, to_currency: str) -> Decimal:
        src = from_currency.strip().upper()
        dst = to_currency.strip().upper()
        if src == dst:
            return Decimal(1)

        if src not in self._rates or dst not in self._rates:
            raise RateNotAvailableError(src, dst, "currency not in static_rates")

        return self._rates[dst] / self._rates[src]


class ApiRateProvider(RateProvider):
    """Real-time rates fetched over HTTPS using the Python standard library."""

    def __init__(
        self,
        rates_config: RatesConfig,
        urlopen: Callable[..., Any] | None = None,
    ) -> None:
        if rates_config.api is None:
            raise ConfigError("Config section 'rates.api' is required when provider is 'api'")
        self._api_config = rates_config.api
        self._urlopen = urlopen or urllib_request.urlopen

    def _build_url(self, src: str, dst: str) -> str:
        url = self._api_config.base_url
        if "{api_key}" in url:
            api_key = os.getenv(self._api_config.api_key_env, "").strip()
            if not api_key:
                raise RateNotAvailableError(
                    src,
                    dst,
                    f"environment variable {self._api_config.api_key_env} is not set",
                )
            url = url.replace("{api_key}", api_key)

        if "{base}" in url:
            return url.replace("{base}", src)
        return f"{url.rstrip('/')}/{src}"

    def _fetch_payload(self, url: str, src: str, dst: str) -> dict[str, Any]:
        req = urllib_request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "currency-converter/0.2",
            },
        )
        try:
            with self._urlopen(req, timeout=self._api_config.timeout_seconds) as response:
                body = response.read().decode("utf-8")
        except urllib_error.HTTPError as exc:
            raise RateNotAvailableError(src, dst, f"HTTP {exc.code}: {exc.reason}") from exc
        except (urllib_error.URLError, TimeoutError, OSError, UnicodeDecodeError) as exc:
            raise RateNotAvailableError(src, dst, f"network error: {exc}") from exc

        try:
            payload = json.loads(body, parse_float=Decimal, parse_int=Decimal)
        except json.JSONDecodeError as exc:
            raise RateNotAvailableError(src, dst, f"invalid JSON response: {exc}") from exc

        if not isinstance(payload, dict):
            raise RateNotAvailableError(src, dst, "unexpected JSON payload format")
        return payload

    def get_rate(self, from_currency: str, to_currency: str) -> Decimal:
        src = from_currency.strip().upper()
        dst = to_currency.strip().upper()
        if src == dst:
            return Decimal(1)

        url = self._build_url(src, dst)
        payload = self._fetch_payload(url, src, dst)

        if payload.get("result") == "error":
            reason = str(payload.get("error-type") or "API returned error")
            raise RateNotAvailableError(src, dst, reason)

        rates_table = payload.get("rates")
        if rates_table is None:
            rates_table = payload.get("conversion_rates")
        if not isinstance(rates_table, dict):
            raise RateNotAvailableError(src, dst, "missing rates table in API response")

        if dst not in rates_table:
            raise RateNotAvailableError(src, dst, f"target currency '{dst}' not in API response")

        return _parse_rate_value(rates_table[dst], src, dst)


class ForexPythonRateProvider(RateProvider):
    """Optional rate provider backed by forex-python (CurrencyRates)."""

    def __init__(self, client: Any | None = None) -> None:
        if client is not None:
            self._client = client
            return
        try:
            from forex_python.converter import CurrencyRates
        except ImportError as exc:
            raise ConfigError(
                "Provider 'forex' requires forex-python. "
                "Install it with: pip install 'currency-converter[forex]'"
            ) from exc
        self._client = CurrencyRates()

    def get_rate(self, from_currency: str, to_currency: str) -> Decimal:
        src = from_currency.strip().upper()
        dst = to_currency.strip().upper()
        if src == dst:
            return Decimal(1)

        try:
            raw_rate = self._client.get_rate(src, dst)
        except Exception as exc:
            raise RateNotAvailableError(src, dst, str(exc)) from exc

        return _parse_rate_value(raw_rate, src, dst)


def create_rate_provider(config: AppConfig) -> RateProvider:
    """Factory: create the rate provider specified in config."""
    provider = config.rates.provider.lower()
    if provider == "api":
        return ApiRateProvider(config.rates)
    if provider == "static":
        return StaticRateProvider(config.rates, config.default_base)
    if provider == "forex":
        return ForexPythonRateProvider()
    raise ConfigError(f"Unknown rates provider: {config.rates.provider}")
