"""Currency converter tool — convert amounts between currencies."""

from currency_converter.converter import CurrencyConverter
from currency_converter.exceptions import (
    ConfigError,
    CurrencyConverterError,
    CurrencyNotSupportedError,
    InvalidAmountError,
    RateNotAvailableError,
)
from currency_converter.models import ConversionRequest, ConversionResult

__version__ = "0.2.0"
__all__ = [
    "ConfigError",
    "ConversionRequest",
    "ConversionResult",
    "CurrencyConverter",
    "CurrencyConverterError",
    "CurrencyNotSupportedError",
    "InvalidAmountError",
    "RateNotAvailableError",
    "__version__",
]
