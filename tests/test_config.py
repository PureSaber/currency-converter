"""Tests for configuration loading and validation."""

from decimal import Decimal
from pathlib import Path

import pytest

from currency_converter.config import AppConfig, default_config_path, load_config
from currency_converter.exceptions import ConfigError


def test_load_default_config(default_config: AppConfig) -> None:
    assert default_config.default_base == "USD"
    assert isinstance(default_config.supported_currencies, tuple)
    assert "EUR" in default_config.supported_currencies
    assert default_config.rates.provider == "api"
    assert default_config.rates.static_rates["USD"] == Decimal("1.0")
    assert default_config.rates.api is not None
    assert default_config.rates.api.base_url == "https://open.er-api.com/v6/latest"


def test_default_config_is_immutable(default_config: AppConfig) -> None:
    with pytest.raises(TypeError):
        default_config.rates.static_rates["BTC"] = Decimal(1)  # type: ignore[index]


def test_is_supported(default_config: AppConfig) -> None:
    assert default_config.is_supported("usd")
    assert default_config.is_supported(" eur ")
    assert not default_config.is_supported("XXX")


def test_default_config_path_exists() -> None:
    assert default_config_path().exists()


def test_load_config_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="Failed to read config"):
        load_config(tmp_path / "missing.yaml")


def test_load_config_invalid_yaml_raises(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.yaml"
    bad_file.write_text("default_base: [unclosed", encoding="utf-8")
    with pytest.raises(ConfigError, match="Invalid YAML"):
        load_config(bad_file)


def test_load_config_missing_required_field_raises(tmp_path: Path) -> None:
    incomplete = tmp_path / "incomplete.yaml"
    incomplete.write_text("default_base: USD\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="Missing required config field"):
        load_config(incomplete)


@pytest.mark.parametrize("bad_rate", ["0", "-1.5", "true", ".nan", ".inf"])
def test_load_config_rejects_invalid_static_rate(tmp_path: Path, bad_rate: str) -> None:
    cfg = tmp_path / "bad_rate.yaml"
    cfg.write_text(
        f"""
default_base: USD
supported_currencies: [USD, EUR]
rates:
  provider: static
  static_rates:
    USD: 1.0
    EUR: {bad_rate}
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_config(cfg)


def test_load_config_rejects_invalid_timeout(tmp_path: Path) -> None:
    cfg = tmp_path / "bad_timeout.yaml"
    cfg.write_text(
        """
default_base: USD
supported_currencies: [USD, EUR]
rates:
  provider: api
  api:
    base_url: "https://open.er-api.com/v6/latest"
    timeout_seconds: 0
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="timeout_seconds"):
        load_config(cfg)
