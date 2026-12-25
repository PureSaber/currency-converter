"""Tests for conversion logic and input validation."""

from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from currency_converter.config import AppConfig
from currency_converter.converter import CurrencyConverter
from currency_converter.exceptions import (
    CurrencyNotSupportedError,
    InvalidAmountError,
    RateNotAvailableError,
)
from currency_converter.models import ConversionRequest


def test_validate_rejects_negative_amount(static_config: AppConfig) -> None:
    converter = CurrencyConverter(static_config)
    request = ConversionRequest(amount=-1.0, from_currency="USD", to_currency="EUR")
    with pytest.raises(InvalidAmountError):
        converter.convert(request)


@pytest.mark.parametrize("bad_amount", [float("nan"), float("inf"), float("-inf"), "NaN", "inf"])
def test_validate_rejects_non_finite_amount(
    static_config: AppConfig, bad_amount: float | str
) -> None:
    converter = CurrencyConverter(static_config)
    request = ConversionRequest(amount=bad_amount, from_currency="USD", to_currency="EUR")
    with pytest.raises(InvalidAmountError):
        converter.convert(request)


@pytest.mark.parametrize("bad_amount", ["abc", "", True, False])
def test_request_rejects_invalid_amount_type_or_text(bad_amount: object) -> None:
    with pytest.raises(InvalidAmountError):
        ConversionRequest(amount=bad_amount, from_currency="USD", to_currency="EUR")  # type: ignore[arg-type]


def test_validate_rejects_unsupported_currency(static_config: AppConfig) -> None:
    converter = CurrencyConverter(static_config)
    request = ConversionRequest(amount=100, from_currency="USD", to_currency="XXX")
    with pytest.raises(CurrencyNotSupportedError):
        converter.convert(request)


def test_convert_usd_to_eur_with_mock_decimal(static_config: AppConfig) -> None:
    mock_provider = MagicMock()
    mock_provider.get_rate.return_value = Decimal("0.92")

    converter = CurrencyConverter(static_config, rate_provider=mock_provider)
    result = converter.convert(ConversionRequest("100.05", "usd", "eur"))

    assert result.from_currency == "USD"
    assert result.to_currency == "EUR"
    assert result.original_amount == Decimal("100.05")
    assert result.rate == Decimal("0.92")
    assert result.converted_amount == Decimal("92.0460")
    mock_provider.get_rate.assert_called_once_with("USD", "EUR")


def test_convert_accepts_float_from_custom_provider(static_config: AppConfig) -> None:
    mock_provider = MagicMock()
    mock_provider.get_rate.return_value = 0.92

    converter = CurrencyConverter(static_config, rate_provider=mock_provider)
    result = converter.convert(ConversionRequest(100, "USD", "EUR"))
    assert result.converted_amount == Decimal("92.00")


def test_convert_rejects_invalid_rate_from_provider(static_config: AppConfig) -> None:
    mock_provider = MagicMock()
    mock_provider.get_rate.return_value = Decimal(0)

    converter = CurrencyConverter(static_config, rate_provider=mock_provider)
    with pytest.raises(RateNotAvailableError):
        converter.convert(ConversionRequest(100, "USD", "EUR"))


def test_convert_zero_amount(static_config: AppConfig) -> None:
    converter = CurrencyConverter(static_config)
    result = converter.convert(ConversionRequest(0, "USD", "EUR"))
    assert result.converted_amount == Decimal(0)


def test_convert_with_static_provider(static_config: AppConfig) -> None:
    converter = CurrencyConverter(static_config)
    result = converter.convert(ConversionRequest(100, "USD", "EUR"))
    assert result.converted_amount == Decimal("92.00")
