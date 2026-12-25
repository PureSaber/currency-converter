"""Shared fixtures for currency_converter tests."""

from dataclasses import replace

import pytest

from currency_converter.config import AppConfig, load_config


@pytest.fixture
def default_config() -> AppConfig:
    return load_config()


@pytest.fixture
def static_config(default_config: AppConfig) -> AppConfig:
    return replace(
        default_config,
        rates=replace(default_config.rates, provider="static"),
    )
