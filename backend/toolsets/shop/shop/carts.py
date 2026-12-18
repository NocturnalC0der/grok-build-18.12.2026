"""In-process carts for the local harness. One process, no disk."""

from __future__ import annotations

import secrets
from decimal import Decimal

from shop.catalog import get

_carts: dict[str, dict] = {}


def _money(amount: Decimal) -> str:
    return f"{amount.quantize(Decimal('0.01')):.2f}"


def add(product_id: str, qty: int = 1) -> dict:
    product = get(product_id)
    if product is None:
        raise ValueError("unknown product")
    if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
        raise ValueError("qty must be a positive integer")
    total = _money(Decimal(product["price"]) * qty)
    cart_id = "cart_" + secrets.token_hex(4)
    cart = {
        "cart_id": cart_id,
        "items": [
            {
                "product_id": product["id"],
                "name": product["name"],
                "qty": qty,
                "price": product["price"],
            }
        ],
        "total": total,
        "currency": product["currency"],
    }
    _carts[cart_id] = cart
    return cart


def get_cart(cart_id: str) -> dict | None:
    cart = _carts.get(cart_id)
    if cart is None:
        return None
    return {
        "cart_id": cart["cart_id"],
        "items": [dict(item) for item in cart["items"]],
        "total": cart["total"],
        "currency": cart["currency"],
    }
