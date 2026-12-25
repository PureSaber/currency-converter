"""Command-line interface for the currency converter."""

import argparse
import sys
from pathlib import Path

from currency_converter.config import load_config
from currency_converter.converter import CurrencyConverter
from currency_converter.exceptions import CurrencyConverterError
from currency_converter.models import ConversionRequest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="currency-converter",
        description="Convert an amount from one currency to another.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to YAML config file (defaults to bundled config)",
    )
    parser.add_argument("--list-currencies", action="store_true", help="List supported currencies")
    parser.add_argument("--amount", type=str, help="Amount to convert")
    parser.add_argument("--from", dest="from_currency", metavar="CUR", help="Source currency code")
    parser.add_argument("--to", dest="to_currency", metavar="CUR", help="Target currency code")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.list_currencies:
        missing = [
            name
            for name, value in [
                ("amount", args.amount),
                ("from", args.from_currency),
                ("to", args.to_currency),
            ]
            if value is None
        ]
        if missing:
            parser.error(
                f"the following arguments are required: {', '.join('--' + m for m in missing)}"
            )

    try:
        config = load_config(args.config)

        if args.list_currencies:
            print("Supported currencies:")
            for code in config.supported_currencies:
                print(f"  {code}")
            return

        converter = CurrencyConverter(config)
        request = ConversionRequest(
            amount=args.amount,
            from_currency=args.from_currency,
            to_currency=args.to_currency,
        )
        result = converter.convert(request)
    except CurrencyConverterError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(
        f"{result.original_amount:.2f} {result.from_currency} "
        f"= {result.converted_amount:.2f} {result.to_currency} "
        f"(rate: {result.rate:.6f})"
    )


if __name__ == "__main__":
    main()
