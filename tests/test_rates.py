"""Tests for exchange rate providers and factory."""

import io
import json
from dataclasses import replace
from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock
from urllib import error as urllib_error

import pytest

from currency_converter.config import ApiRatesConfig, AppConfig, RatesConfig
from currency_converter.exceptions import ConfigError, RateNotAvailableError
from currency_converter.rates import (
    ApiRateProvider,
    ForexPythonRateProvider,
    StaticRateProvider,
    create_rate_provider,
)


def _response(payload: str) -> io.BytesIO:
    return io.BytesIO(payload.encode("utf-8"))


def test_static_rate_provider_direct_and_cross_rate(static_config: AppConfig) -> None:
    provider = StaticRateProvider(static_config.rates, static_config.default_base)
    assert provider.get_rate("USD", "EUR") == Decimal("0.92")
    assert provider.get_rate("CNY", "EUR") == Decimal("0.92") / Decimal("7.24")


def test_static_rate_provider_same_currency(static_config: AppConfig) -> None:
    provider = StaticRateProvider(static_config.rates, static_config.default_base)
    assert provider.get_rate("USD", "USD") == Decimal(1)


def test_static_rate_provider_missing_currency_raises(static_config: AppConfig) -> None:
    provider = StaticRateProvider(static_config.rates, static_config.default_base)
    with pytest.raises(RateNotAvailableError, match="not in static_rates"):
        provider.get_rate("USD", "AUD")


def test_static_rate_provider_requires_base_currency() -> None:
    rates = RatesConfig(provider="static", static_rates={"EUR": Decimal("0.92")})
    with pytest.raises(ConfigError, match="Base currency 'USD'"):
        StaticRateProvider(rates, "USD")


def test_api_rate_provider_fetches_exact_decimal(default_config: AppConfig) -> None:
    captured: dict[str, Any] = {}

    def fake_urlopen(req: Any, timeout: float) -> io.BytesIO:
        captured["url"] = req.full_url
        captured["timeout"] = timeout
        body = json.dumps({"result": "success", "rates": {"USD": 1, "EUR": 0.934272}})
        return _response(body)

    provider = ApiRateProvider(default_config.rates, urlopen=fake_urlopen)
    rate = provider.get_rate("USD", "EUR")

    assert rate == Decimal("0.934272")
    assert captured["url"] == "https://open.er-api.com/v6/latest/USD"
    assert captured["timeout"] == 10.0


def test_api_rate_provider_supports_placeholders_and_conversion_rates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EXCHANGE_RATE_API_KEY", "secret-key-123")
    captured_urls: list[str] = []

    def fake_urlopen(req: Any, timeout: float) -> io.BytesIO:
        captured_urls.append(req.full_url)
        body = json.dumps({"result": "success", "conversion_rates": {"JPY": 152.35}})
        return _response(body)

    rates = RatesConfig(
        provider="api",
        api=ApiRatesConfig(
            base_url="https://v6.exchangerate-api.com/v6/{api_key}/latest/{base}",
            timeout_seconds=5,
        ),
    )
    provider = ApiRateProvider(rates, urlopen=fake_urlopen)
    assert provider.get_rate("USD", "JPY") == Decimal("152.35")
    assert captured_urls == ["https://v6.exchangerate-api.com/v6/secret-key-123/latest/USD"]


def test_api_rate_provider_missing_api_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EXCHANGE_RATE_API_KEY", raising=False)
    rates = RatesConfig(
        provider="api",
        api=ApiRatesConfig(base_url="https://v6.exchangerate-api.com/v6/{api_key}/latest"),
    )
    provider = ApiRateProvider(rates, urlopen=MagicMock())
    with pytest.raises(RateNotAvailableError, match="EXCHANGE_RATE_API_KEY"):
        provider.get_rate("USD", "EUR")


def test_api_rate_provider_same_currency_skips_network(default_config: AppConfig) -> None:
    mock_urlopen = MagicMock()
    provider = ApiRateProvider(default_config.rates, urlopen=mock_urlopen)
    assert provider.get_rate("USD", "USD") == Decimal(1)
    mock_urlopen.assert_not_called()


def test_api_rate_provider_wraps_http_and_network_errors(default_config: AppConfig) -> None:
    def raise_http(req: Any, timeout: float) -> Any:
        raise urllib_error.HTTPError(req.full_url, 503, "Service Unavailable", {}, io.BytesIO(b""))

    def raise_url(req: Any, timeout: float) -> Any:
        raise urllib_error.URLError("DNS lookup failed")

    def bad_json(req: Any, timeout: float) -> io.BytesIO:
        return _response("<html>not json</html>")

    def api_error(req: Any, timeout: float) -> io.BytesIO:
        return _response(json.dumps({"result": "error", "error-type": "unsupported-code"}))

    def missing_target(req: Any, timeout: float) -> io.BytesIO:
        return _response(json.dumps({"result": "success", "rates": {"USD": 1}}))

    for opener, match in [
        (raise_http, "HTTP 503"),
        (raise_url, "network error"),
        (bad_json, "invalid JSON"),
        (api_error, "unsupported-code"),
        (missing_target, "not in API response"),
    ]:
        provider = ApiRateProvider(default_config.rates, urlopen=opener)
        with pytest.raises(RateNotAvailableError, match=match):
            provider.get_rate("USD", "EUR")


def test_forex_provider_success_and_error_wrapping() -> None:
    mock_client = MagicMock()
    mock_client.get_rate.return_value = 7.25

    provider = ForexPythonRateProvider(client=mock_client)
    assert provider.get_rate("USD", "USD") == Decimal(1)
    assert provider.get_rate("USD", "CNY") == Decimal("7.25")
    mock_client.get_rate.assert_called_once_with("USD", "CNY")

    failing_client = MagicMock()
    failing_client.get_rate.side_effect = RuntimeError("upstream timeout")
    failing_provider = ForexPythonRateProvider(client=failing_client)
    with pytest.raises(RateNotAvailableError, match="upstream timeout"):
        failing_provider.get_rate("USD", "CNY")


def test_create_rate_provider_factory(default_config: AppConfig, static_config: AppConfig) -> None:
    assert isinstance(create_rate_provider(default_config), ApiRateProvider)
    assert isinstance(create_rate_provider(static_config), StaticRateProvider)

    unknown = replace(
        default_config,
        rates=replace(default_config.rates, provider="unknown"),
    )
    with pytest.raises(ConfigError, match="Unknown rates provider"):
        create_rate_provider(unknown)
