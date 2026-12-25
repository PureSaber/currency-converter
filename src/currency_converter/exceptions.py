"""Custom exceptions for the currency converter."""

from typing import Any


class CurrencyConverterError(Exception):
    """Base exception for all converter errors."""


class ConfigError(CurrencyConverterError):
    """Raised when configuration cannot be loaded or is invalid."""


class CurrencyNotSupportedError(CurrencyConverterError):
    """Raised when a currency code is not in the configured allowlist."""

    def __init__(self, currency: str, supported: tuple[str, ...] | list[str]) -> None:
        self.currency = currency
        self.supported = tuple(supported)
        super().__init__(
            f"Unsupported currency: {currency}. Supported: {', '.join(self.supported)}"
        )


class InvalidAmountError(CurrencyConverterError):
    """Raised when the amount is negative, non-finite, or not a valid number."""

    def __init__(self, amount: Any) -> None:
        self.amount = amount
        super().__init__(f"Invalid amount: {amount}. Amount must be a finite non-negative number.")


class RateNotAvailableError(CurrencyConverterError):
    """Raised when an exchange rate cannot be fetched or computed."""

    def __init__(self, from_currency: str, to_currency: str, reason: str = "") -> None:
        self.from_currency = from_currency
        self.to_currency = to_currency
        msg = f"Rate unavailable: {from_currency} -> {to_currency}"
        if reason:
            msg = f"{msg} ({reason})"
        super().__init__(msg)
