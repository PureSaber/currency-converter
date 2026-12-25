"""Data models for conversion input and output."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation

from currency_converter.exceptions import InvalidAmountError

AmountInput = Decimal | int | float | str


def coerce_amount(value: AmountInput) -> Decimal:
    """Convert supported numeric inputs to Decimal without binary float drift."""
    if isinstance(value, bool):
        raise InvalidAmountError(value)
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float, str)):
        raw = value.strip() if isinstance(value, str) else str(value)
        try:
            return Decimal(raw)
        except InvalidOperation as exc:
            raise InvalidAmountError(value) from exc
    raise InvalidAmountError(value)


@dataclass(frozen=True)
class ConversionRequest:
    """Input for a single currency conversion."""

    amount: Decimal
    from_currency: str
    to_currency: str

    def __init__(
        self,
        amount: AmountInput,
        from_currency: str,
        to_currency: str,
    ) -> None:
        object.__setattr__(self, "amount", coerce_amount(amount))
        object.__setattr__(self, "from_currency", from_currency.strip().upper())
        object.__setattr__(self, "to_currency", to_currency.strip().upper())


@dataclass(frozen=True)
class ConversionResult:
    """Output of a successful conversion."""

    request: ConversionRequest
    converted_amount: Decimal
    rate: Decimal
    timestamp: datetime

    @property
    def from_currency(self) -> str:
        return self.request.from_currency

    @property
    def to_currency(self) -> str:
        return self.request.to_currency

    @property
    def original_amount(self) -> Decimal:
        return self.request.amount
