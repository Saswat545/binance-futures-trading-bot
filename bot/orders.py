"""
High-level order management layer.
Builds and submits order payloads; formats responses for display.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Optional

from bot.client import BinanceFuturesClient, BinanceClientError
from bot.logging_config import setup_logger
from bot.validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
)

log = setup_logger("orders")


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def _fmt(val: Any, decimals: int = 8) -> str:
    """Format a numeric value from the API (string or number) to fixed decimals."""
    try:
        return f"{float(val):.{decimals}f}"
    except (TypeError, ValueError):
        return str(val)


def format_order_summary(order: Dict[str, Any]) -> str:
    """Return a human-readable summary string for a completed order response."""
    lines = [
        "┌─────────────────────────────────────────────┐",
        "│            ORDER RESULT SUMMARY              │",
        "├─────────────────────────────────────────────┤",
        f"│  Order ID   : {order.get('orderId', 'N/A'):<29}│",
        f"│  Symbol     : {order.get('symbol', 'N/A'):<29}│",
        f"│  Side       : {order.get('side', 'N/A'):<29}│",
        f"│  Type       : {order.get('type', 'N/A'):<29}│",
        f"│  Status     : {order.get('status', 'N/A'):<29}│",
        f"│  Orig Qty   : {_fmt(order.get('origQty', 0), 6):<29}│",
        f"│  Exec Qty   : {_fmt(order.get('executedQty', 0), 6):<29}│",
        f"│  Avg Price  : {_fmt(order.get('avgPrice', 0), 4):<29}│",
    ]
    if order.get("price") and float(order.get("price", 0)) > 0:
        lines.append(f"│  Limit Price: {_fmt(order.get('price'), 4):<29}│")
    lines += [
        f"│  Time InFrc : {order.get('timeInForce', 'N/A'):<29}│",
        "└─────────────────────────────────────────────┘",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Core placement functions
# ---------------------------------------------------------------------------

def place_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float | Decimal,
) -> Dict[str, Any]:
    """
    Place a MARKET order on Binance Futures Testnet.

    Returns the raw API response dict.
    """
    sym = validate_symbol(symbol)
    sd = validate_side(side)
    qty = validate_quantity(quantity)

    log.info("Placing MARKET order: %s %s %.6f", sd, sym, qty)

    payload = {
        "symbol": sym,
        "side": sd,
        "type": "MARKET",
        "quantity": str(qty),
    }

    return client.place_order(**payload)


def place_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float | Decimal,
    price: str | float | Decimal,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """
    Place a LIMIT order on Binance Futures Testnet.

    Args:
        time_in_force: GTC (default), IOC, or FOK.

    Returns the raw API response dict.
    """
    sym = validate_symbol(symbol)
    sd = validate_side(side)
    qty = validate_quantity(quantity)
    px = validate_price(price, "LIMIT")

    log.info("Placing LIMIT order: %s %s %.6f @ %.4f (%s)", sd, sym, qty, px, time_in_force)

    payload = {
        "symbol": sym,
        "side": sd,
        "type": "LIMIT",
        "quantity": str(qty),
        "price": str(px),
        "timeInForce": time_in_force.upper(),
    }

    return client.place_order(**payload)


def place_stop_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float | Decimal,
    stop_price: str | float | Decimal,
) -> Dict[str, Any]:
    """
    Place a STOP_MARKET order (bonus order type).

    When the mark price crosses `stop_price`, a market order is triggered.
    """
    sym = validate_symbol(symbol)
    sd = validate_side(side)
    qty = validate_quantity(quantity)
    sp = validate_stop_price(stop_price, "STOP_MARKET")

    log.info("Placing STOP_MARKET order: %s %s %.6f stopPrice=%.4f", sd, sym, qty, sp)

    payload = {
        "symbol": sym,
        "side": sd,
        "type": "STOP_MARKET",
        "quantity": str(qty),
        "stopPrice": str(sp),
    }

    return client.place_order(**payload)


# ---------------------------------------------------------------------------
# Unified dispatcher (used by CLI)
# ---------------------------------------------------------------------------

def place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float | Decimal,
    price: Optional[str | float | Decimal] = None,
    stop_price: Optional[str | float | Decimal] = None,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """
    Unified order dispatcher — routes to the correct placement function.

    Raises:
        ValueError:          on invalid input parameters.
        BinanceClientError:  on API-level errors.
        httpx.RequestError:  on network failures.
    """
    ot = validate_order_type(order_type)

    if ot == "MARKET":
        return place_market_order(client, symbol, side, quantity)
    elif ot == "LIMIT":
        if price is None:
            raise ValueError("--price is required for LIMIT orders.")
        return place_limit_order(client, symbol, side, quantity, price, time_in_force)
    elif ot == "STOP_MARKET":
        if stop_price is None:
            raise ValueError("--stop-price is required for STOP_MARKET orders.")
        return place_stop_market_order(client, symbol, side, quantity, stop_price)
    else:
        raise ValueError(f"Unsupported order type: {ot}")
