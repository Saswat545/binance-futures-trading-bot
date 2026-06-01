#!/usr/bin/env python3
"""
Binance Futures Testnet Trading Bot — CLI entry point.

Usage examples:
    python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
    python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 60000
    python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 58000
    python cli.py info
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap

import httpx

from bot.client import BinanceFuturesClient, BinanceClientError
from bot.logging_config import setup_logger
from bot.orders import place_order, format_order_summary
from bot.validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
)

# ---------------------------------------------------------------------------
# Colour helpers (no external deps)
# ---------------------------------------------------------------------------
_USE_COLOUR = sys.stdout.isatty()


def _c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _USE_COLOUR else text


def green(t: str) -> str:  return _c(t, "92")
def red(t: str) -> str:    return _c(t, "91")
def yellow(t: str) -> str: return _c(t, "93")
def bold(t: str) -> str:   return _c(t, "1")
def cyan(t: str) -> str:   return _c(t, "96")


# ---------------------------------------------------------------------------
# Credential loading
# ---------------------------------------------------------------------------

def _load_credentials() -> tuple[str, str]:
    """Read API credentials from env vars."""
    key = os.environ.get("BINANCE_TESTNET_API_KEY", "").strip()
    secret = os.environ.get("BINANCE_TESTNET_API_SECRET", "").strip()
    if not key or not secret:
        print(red("\n[ERROR] API credentials not set."))
        print(
            yellow(
                "Export them before running:\n"
                "  export BINANCE_TESTNET_API_KEY='<your_key>'\n"
                "  export BINANCE_TESTNET_API_SECRET='<your_secret>'\n"
            )
        )
        sys.exit(1)
    return key, secret


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------

def cmd_place(args: argparse.Namespace, log: "logging.Logger") -> None:
    """Handle the 'place' sub-command."""
    # --- Validate inputs early so errors are clear before any API call ---
    try:
        symbol = validate_symbol(args.symbol)
        side = validate_side(args.side)
        order_type = validate_order_type(args.type)
        quantity = validate_quantity(args.quantity)
    except ValueError as exc:
        print(red(f"\n[VALIDATION ERROR] {exc}\n"))
        log.error("Validation failed: %s", exc)
        sys.exit(2)

    # --- Print request summary ---
    print(bold(cyan("\n══════════════════════════════════════════════")))
    print(bold(cyan("  Binance Futures Testnet — Order Request")))
    print(bold(cyan("══════════════════════════════════════════════")))
    print(f"  Symbol     : {bold(symbol)}")
    print(f"  Side       : {green(side) if side == 'BUY' else red(side)}")
    print(f"  Order Type : {bold(order_type)}")
    print(f"  Quantity   : {quantity}")
    if args.price:
        print(f"  Price      : {args.price}")
    if args.stop_price:
        print(f"  Stop Price : {args.stop_price}")
    if order_type == "LIMIT":
        print(f"  TIF        : {args.time_in_force}")
    print(bold(cyan("══════════════════════════════════════════════\n")))

    key, secret = _load_credentials()

    log.info(
        "CLI place command — symbol=%s side=%s type=%s qty=%s price=%s stop_price=%s",
        symbol, side, order_type, quantity, args.price, args.stop_price,
    )

    with BinanceFuturesClient(api_key=key, api_secret=secret) as client:
        try:
            result = place_order(
                client=client,
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                price=args.price,
                stop_price=args.stop_price,
                time_in_force=args.time_in_force,
            )
        except ValueError as exc:
            print(red(f"\n[VALIDATION ERROR] {exc}\n"))
            log.error("Validation error: %s", exc)
            sys.exit(2)
        except BinanceClientError as exc:
            print(red(f"\n[API ERROR] {exc}\n"))
            log.error("BinanceClientError: %s", exc)
            sys.exit(3)
        except httpx.TimeoutException:
            print(red("\n[NETWORK ERROR] Request timed out. Check your connection.\n"))
            log.error("Request timed out.")
            sys.exit(4)
        except httpx.RequestError as exc:
            print(red(f"\n[NETWORK ERROR] {exc}\n"))
            log.error("Network error: %s", exc)
            sys.exit(4)

    # --- Print result ---
    print(format_order_summary(result))
    print(green("\n✔  Order placed successfully!\n"))

    if args.json:
        print(bold("Raw JSON response:"))
        print(json.dumps(result, indent=2))


def cmd_info(args: argparse.Namespace, log: "logging.Logger") -> None:
    """Handle the 'info' sub-command (account info)."""
    key, secret = _load_credentials()

    with BinanceFuturesClient(api_key=key, api_secret=secret) as client:
        try:
            server_time = client.get_server_time()
            account = client.get_account()
        except (BinanceClientError, httpx.RequestError) as exc:
            print(red(f"\n[ERROR] {exc}\n"))
            log.error("info command failed: %s", exc)
            sys.exit(3)

    print(bold(cyan("\n══════════════════ Account Info ══════════════════")))
    print(f"  Server time (ms) : {server_time.get('serverTime')}")
    print(f"  Can Trade        : {account.get('canTrade')}")
    print(f"  Total Wallet Bal : {account.get('totalWalletBalance')} USDT")
    print(f"  Avail Balance    : {account.get('availableBalance')} USDT")
    print(f"  Total Unrealised : {account.get('totalUnrealizedProfit')} USDT")
    print(bold(cyan("════════════════════════════════════════════════════\n")))


# ---------------------------------------------------------------------------
# Parser construction
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description=textwrap.dedent(
            """\
            Binance Futures Testnet Trading Bot
            ─────────────────────────────────────
            Place MARKET, LIMIT, or STOP_MARKET orders on the USDT-M Testnet.

            Credentials are read from environment variables:
              BINANCE_TESTNET_API_KEY
              BINANCE_TESTNET_API_SECRET
            """
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--log-dir", default="logs", metavar="DIR",
        help="Directory for log files (default: logs/)",
    )

    sub = parser.add_subparsers(dest="command", required=True, title="commands")

    # --- place ---
    place_p = sub.add_parser(
        "place",
        help="Place a new futures order",
        description="Place a MARKET, LIMIT, or STOP_MARKET order on Binance Futures Testnet.",
    )
    place_p.add_argument("--symbol",   required=True, help="Trading pair, e.g. BTCUSDT")
    place_p.add_argument("--side",     required=True, choices=["BUY", "SELL"], help="Order side")
    place_p.add_argument("--type",     required=True, dest="type",
                         choices=["MARKET", "LIMIT", "STOP_MARKET"], help="Order type")
    place_p.add_argument("--quantity", required=True, type=str, help="Order quantity")
    place_p.add_argument("--price",    default=None,  help="Limit price (required for LIMIT)")
    place_p.add_argument("--stop-price", dest="stop_price", default=None,
                         help="Stop price (required for STOP_MARKET)")
    place_p.add_argument("--tif", dest="time_in_force", default="GTC",
                         choices=["GTC", "IOC", "FOK"],
                         help="Time-in-force for LIMIT orders (default: GTC)")
    place_p.add_argument("--json", action="store_true", help="Also print raw JSON response")

    # --- info ---
    sub.add_parser("info", help="Show account info and balance")

    return parser


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    log = setup_logger("cli", log_dir=args.log_dir)
    log.debug("CLI invoked with args: %s", vars(args))

    if args.command == "place":
        cmd_place(args, log)
    elif args.command == "info":
        cmd_info(args, log)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
