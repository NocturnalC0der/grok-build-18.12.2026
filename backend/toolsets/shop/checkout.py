"""shop_checkout. An act. Returns a waiting ticket and does not charge.

Handles only: addr:something and card:something. No card number, no password.
ctx.secret is not called. The phone has not approved anything yet.
"""

from __future__ import annotations

import re
import secrets

from shop.carts import get_cart

_ADDR = re.compile(r"^addr:[A-Za-z0-9_-]+$")
_CARD = re.compile(r"^card:[A-Za-z0-9_-]+$")
_FORBIDDEN = {
    "card_number",
    "number",
    "pan",
    "cvc",
    "cvv",
    "password",
    "secret",
    "expiry",
}


def run(args, ctx):
    if not isinstance(args, dict):
        raise ValueError("args must be an object")
    found = _FORBIDDEN.intersection(args)
    if found:
        raise ValueError("checkout accepts handles, not payment fields")
    cart_id = args.get("cart")
    addr = args.get("addr")
    card = args.get("card")
    if not isinstance(cart_id, str) or not cart_id:
        raise ValueError("cart is required")
    if not isinstance(addr, str) or not _ADDR.match(addr):
        raise ValueError("addr must be an address handle")
    if not isinstance(card, str) or not _CARD.match(card):
        raise ValueError("card must be a card handle")
    cart = get_cart(cart_id)
    if cart is None:
        raise ValueError("unknown cart")
    name = cart["items"][0]["name"] if cart["items"] else "Cart"
    ticket_id = "tkt_" + secrets.token_hex(4)
    return {
        "data": {
            "ticket_id": ticket_id,
            "waiting": True,
            "cart": cart_id,
            "addr": addr,
            "card": card,
        },
        "summary": f"Shop · {name} · €{cart['total']} · {addr} · {card}",
    }
