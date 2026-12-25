"""Core currency conversion logic."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from currency_converter.config import AppConfig
from currency_converter.exceptions import (
    CurrencyNotSupportedError,
    InvalidAmountError,
    RateNotAvailableError,
)
from currency_converter.models import ConversionRequest, ConversionResult
from currency_converter.rates import RateProvider, create_rate_provider


class CurrencyConverter:
    """Convert amounts between currencies using a pluggable rate provider."""

    def __init__(self, config: AppConfig, rate_provider: RateProvider | None = None) -> None:
        self._config = config
        self._rate_provider = rate_provider or create_rate_provider(config)

    @property
    def supported_currencies(self) -> tuple[str, ...]:
        return self._config.supported_currencies

    def convert(self, request: ConversionRequest) -> ConversionResult:
        """
        Convert *request.amount* from *request.from_currency* to *request.to_currency*.

        Raises:
            InvalidAmountError: amount is negative or not finite
            CurrencyNotSupportedError: currency not in supported list
            RateNotAvailableError: rate cannot be obtained or is invalid
        """
        self._validate_request(request)

        raw_rate = self._rate_provider.get_rate(request.from_currency, request.to_currency)
        rate = self._normalize_rate(raw_rate, request.from_currency, request.to_currency)
        converted = request.amount * rate

        return ConversionResult(
            request=request,
            converted_amount=converted,
            rate=rate,
            timestamp=datetime.now(timezone.utc),
        )

    def _validate_request(self, request: ConversionRequest) -> None:
        if not request.amount.is_finite() or request.amount < 0:
            raise InvalidAmountError(request.amount)
        for currency in (request.from_currency, request.to_currency):
            if not self._config.is_supported(currency):
                raise CurrencyNotSupportedError(currency, self._config.supported_currencies)

    @staticmethod
    def _normalize_rate(raw_rate: Decimal | float | str, src: str, dst: str) -> Decimal:
        if isinstance(raw_rate, bool):
            raise RateNotAvailableError(src, dst, f"invalid rate: {raw_rate!r}")
        try:
            rate = raw_rate if isinstance(raw_rate, Decimal) else Decimal(str(raw_rate))
        except InvalidOperation as exc:
            raise RateNotAvailableError(src, dst, f"invalid rate: {raw_rate!r}") from exc
        if not rate.is_finite() or rate <= 0:
            raise RateNotAvailableError(src, dst, f"invalid rate: {raw_rate!r}")
        return rate
