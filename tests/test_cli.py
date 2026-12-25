"""Tests for the command-line interface."""

from pathlib import Path

import pytest

from currency_converter.cli import main


def _write_static_config(tmp_path: Path, provider: str = "static") -> Path:
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"""
default_base: USD
supported_currencies:
  - USD
  - EUR
  - CNY
rates:
  provider: {provider}
  static_rates:
    USD: 1.0
    EUR: 0.92
    CNY: 7.24
""",
        encoding="utf-8",
    )
    return cfg


def test_cli_list_currencies(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = _write_static_config(tmp_path)
    main(["--config", str(cfg), "--list-currencies"])
    out = capsys.readouterr().out
    assert "Supported currencies:" in out
    assert "USD" in out
    assert "EUR" in out


def test_cli_convert_static(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = _write_static_config(tmp_path)
    main(["--config", str(cfg), "--amount", "100", "--from", "usd", "--to", "eur"])
    out = capsys.readouterr().out.strip()
    assert out == "100.00 USD = 92.00 EUR (rate: 0.920000)"


def test_cli_missing_args_exits_2() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--amount", "100"])
    assert exc.value.code == 2


@pytest.mark.parametrize("bad_amount", ["-5", "nan", "inf", "abc"])
def test_cli_invalid_amount_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], bad_amount: str
) -> None:
    cfg = _write_static_config(tmp_path)
    with pytest.raises(SystemExit) as exc:
        main(["--config", str(cfg), "--amount", bad_amount, "--from", "USD", "--to", "EUR"])
    assert exc.value.code == 1
    assert "Error: Invalid amount" in capsys.readouterr().err


def test_cli_missing_config_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--config", str(tmp_path / "nope.yaml"), "--list-currencies"])
    assert exc.value.code == 1
    assert "Error: Failed to read config" in capsys.readouterr().err


def test_cli_unknown_provider_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = _write_static_config(tmp_path, provider="bogus")
    with pytest.raises(SystemExit) as exc:
        main(["--config", str(cfg), "--amount", "10", "--from", "USD", "--to", "EUR"])
    assert exc.value.code == 1
    assert "Error: Unknown rates provider" in capsys.readouterr().err
