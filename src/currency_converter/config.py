"""Configuration loading from YAML and environment variables."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from importlib import resources
from pathlib import Path
from types import MappingProxyType
from typing import Any

import yaml
from dotenv import load_dotenv

from currency_converter.exceptions import ConfigError


def _parse_positive_decimal(value: Any, field_name: str) -> Decimal:
    if isinstance(value, bool):
        raise ConfigError(f"Config field '{field_name}' must be a positive number, got {value!r}")
    try:
        parsed = value if isinstance(value, Decimal) else Decimal(str(value))
    except InvalidOperation as exc:
        raise ConfigError(
            f"Config field '{field_name}' must be a positive number, got {value!r}"
        ) from exc
    if not parsed.is_finite() or parsed <= 0:
        raise ConfigError(f"Config field '{field_name}' must be finite and > 0, got {value!r}")
    return parsed


@dataclass(frozen=True)
class ApiRatesConfig:
    base_url: str
    timeout_seconds: float = 10.0
    api_key_env: str = "EXCHANGE_RATE_API_KEY"

    def __post_init__(self) -> None:
        if not isinstance(self.base_url, str) or not self.base_url.strip():
            raise ConfigError("Config field 'rates.api.base_url' must be a non-empty string")
        object.__setattr__(self, "base_url", self.base_url.strip())

        if isinstance(self.timeout_seconds, bool) or not isinstance(
            self.timeout_seconds, (int, float)
        ):
            raise ConfigError("Config field 'rates.api.timeout_seconds' must be a positive number")
        timeout = float(self.timeout_seconds)
        if not Decimal(str(timeout)).is_finite() or timeout <= 0:
            raise ConfigError("Config field 'rates.api.timeout_seconds' must be finite and > 0")
        object.__setattr__(self, "timeout_seconds", timeout)


@dataclass(frozen=True)
class RatesConfig:
    provider: str
    static_rates: Mapping[str, Decimal] = field(default_factory=lambda: MappingProxyType({}))
    api: ApiRatesConfig | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.provider, str) or not self.provider.strip():
            raise ConfigError("Config field 'rates.provider' must be a non-empty string")
        object.__setattr__(self, "provider", self.provider.strip().lower())

        normalized: dict[str, Decimal] = {}
        for code, rate in self.static_rates.items():
            if not isinstance(code, str) or not code.strip():
                raise ConfigError("Currency codes in 'rates.static_rates' must be non-empty strings")
            key = code.strip().upper()
            normalized[key] = _parse_positive_decimal(rate, f"rates.static_rates.{key}")
        object.__setattr__(self, "static_rates", MappingProxyType(normalized))


@dataclass(frozen=True)
class AppConfig:
    """Immutable application configuration."""

    default_base: str
    supported_currencies: tuple[str, ...]
    rates: RatesConfig

    def __post_init__(self) -> None:
        if not isinstance(self.default_base, str) or not self.default_base.strip():
            raise ConfigError("Config field 'default_base' must be a non-empty string")
        object.__setattr__(self, "default_base", self.default_base.strip().upper())

        if isinstance(self.supported_currencies, str) or not self.supported_currencies:
            raise ConfigError("Config field 'supported_currencies' must be a non-empty list")
        currencies: list[str] = []
        for code in self.supported_currencies:
            if not isinstance(code, str) or not code.strip():
                raise ConfigError("Entries in 'supported_currencies' must be non-empty strings")
            normalized = code.strip().upper()
            if normalized not in currencies:
                currencies.append(normalized)
        object.__setattr__(self, "supported_currencies", tuple(currencies))

    def is_supported(self, currency: str) -> bool:
        return currency.strip().upper() in self.supported_currencies


def _parse_config_mapping(raw: Any) -> AppConfig:
    if not isinstance(raw, dict):
        raise ConfigError("Config file must contain a YAML mapping")

    for required in ("default_base", "supported_currencies", "rates"):
        if required not in raw:
            raise ConfigError(f"Missing required config field: '{required}'")

    rates_raw = raw["rates"]
    if not isinstance(rates_raw, dict):
        raise ConfigError("Config field 'rates' must be a mapping")
    if "provider" not in rates_raw:
        raise ConfigError("Missing required config field: 'rates.provider'")

    static_rates_raw = rates_raw.get("static_rates")
    if static_rates_raw is None:
        static_rates_raw = {}
    elif not isinstance(static_rates_raw, dict):
        raise ConfigError("Config field 'rates.static_rates' must be a mapping")

    api_raw = rates_raw.get("api")
    if api_raw is None:
        api_config = None
    elif isinstance(api_raw, dict):
        if "base_url" not in api_raw:
            raise ConfigError("Missing required config field: 'rates.api.base_url'")
        api_config = ApiRatesConfig(
            base_url=api_raw["base_url"],
            timeout_seconds=api_raw.get("timeout_seconds", 10.0),
            api_key_env=api_raw.get("api_key_env", "EXCHANGE_RATE_API_KEY"),
        )
    else:
        raise ConfigError("Config field 'rates.api' must be a mapping")

    return AppConfig(
        default_base=raw["default_base"],
        supported_currencies=raw["supported_currencies"],
        rates=RatesConfig(
            provider=rates_raw["provider"],
            static_rates=static_rates_raw,
            api=api_config,
        ),
    )


def load_config(config_path: Path | None = None) -> AppConfig:
    """Load and validate application config from a YAML file or the bundled default."""
    load_dotenv()

    try:
        if config_path is None:
            resource = resources.files("currency_converter").joinpath("configs/default.yaml")
            text = resource.read_text(encoding="utf-8")
        else:
            text = Path(config_path).read_text(encoding="utf-8")
    except OSError as exc:
        target = str(config_path) if config_path is not None else "bundled default config"
        raise ConfigError(f"Failed to read config ({target}): {exc}") from exc

    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML syntax in config: {exc}") from exc

    return _parse_config_mapping(raw)


def default_config_path() -> Path:
    """Return the path to the bundled default YAML configuration."""
    return Path(__file__).resolve().parent / "configs" / "default.yaml"
