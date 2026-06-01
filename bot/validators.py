"""
Input validation for trading bot CLI arguments.
All validation raises ValueError with descriptive messages on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional


VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}

# Sane guard-rails — not enforced by the exchange but catch obvious typos
MIN_QUANTITY = Decimal("0.000001")
MAX_QUANTITY = Decimal("1_000_000")


def validate_symbol(symbol: str) -> str:
    """Return upper-cased symbol or raise ValueError."""
    s = symbol.strip().upper()
    if not s.isalnum():
        raise ValueError(
            f"Invalid symbol '{symbol}'. Must be alphanumeric (e.g. BTCUSDT)."
        )
    return s


def validate_side(side: str) -> str:
    """Return upper-cased side or raise ValueError."""
    s = side.strip().upper()
    if s not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return s


def validate_order_type(order_type: str) -> str:
    """Return upper-cased order type or raise ValueError."""
    ot = order_type.strip().upper()
    if ot not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return ot


def validate_quantity(quantity: str | float) -> Decimal:
    """Parse and validate order quantity."""
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Invalid quantity '{quantity}'. Must be a positive number.")

    if qty <= 0:
        raise ValueError(f"Quantity must be positive, got {qty}.")
    if qty < MIN_QUANTITY:
        raise ValueError(f"Quantity {qty} is below minimum allowed ({MIN_QUANTITY}).")
    if qty > MAX_QUANTITY:
        raise ValueError(f"Quantity {qty} exceeds maximum allowed ({MAX_QUANTITY}).")
    return qty


def validate_price(price: str | float | None, order_type: str) -> Optional[Decimal]:
    """
    Validate price field.
    - Required for LIMIT orders.
    - Forbidden (or ignored) for MARKET orders.
    - Required for STOP_MARKET (used as stopPrice).
    """
    ot = order_type.strip().upper()

    if ot == "MARKET":
        if price is not None:
            # Accept but warn — caller should surface this
            pass
        return None  # price ignored for MARKET

    if price is None:
        raise ValueError(f"Price is required for {ot} orders.")

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Invalid price '{price}'. Must be a positive number.")

    if p <= 0:
        raise ValueError(f"Price must be positive, got {p}.")

    return p


def validate_stop_price(stop_price: str | float | None, order_type: str) -> Optional[Decimal]:
    """Validate stopPrice — only required for STOP_MARKET."""
    if order_type.upper() != "STOP_MARKET":
        return None
    if stop_price is None:
        raise ValueError("stopPrice is required for STOP_MARKET orders.")
    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Invalid stop price '{stop_price}'.")
    if sp <= 0:
        raise ValueError(f"Stop price must be positive, got {sp}.")
    return sp
