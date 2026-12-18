"""shop_checkout. An act: the gate runs it only after the phone approved the ticket.

Takes handles only (addr:..., card:...), never a card number or a password. Inside the toolbox it resolves the
real address and card with ctx.secret, places the order in the demo shop (no real charge: there is no payment
provider yet), and returns the order. The gate scrubs every vault value before the agent sees the result.
"""

from __future__ import annotations

import re
import secrets

from shop.carts import get_cart

_ADDR = re.compile(r"^addr:[A-Za-z0-9_-]+$")
_CARD = re.compile(r"^card:[A-Za-z0-9_-]+$")
_FORBIDDEN = {"card_number", "number", "pan", "cvc", "cvv", "password", "secret", "expiry"}


def run(args, ctx):
    if not isinstance(args, dict):
        raise ValueError("args must be an object")
    if _FORBIDDEN.intersection(args):
        raise ValueError("checkout accepts handles, not payment fields")
    cart_id, addr, card = args.get("cart"), args.get("addr"), args.get("card")
    if not isinstance(cart_id, str) or not cart_id:
        raise ValueError("cart is required")
    if not isinstance(addr, str) or not _ADDR.match(addr):
        raise ValueError("addr must be an address handle")
    if not isinstance(card, str) or not _CARD.match(card):
        raise ValueError("card must be a card handle")
    cart = get_cart(cart_id)
    if cart is None:
        raise ValueError("unknown cart")

    ship_to = ctx.secret(addr)          # real values, only inside the toolbox, only after approval
    card_number = ctx.secret(card)
    name = cart["items"][0]["name"] if cart["items"] else "Cart"
    order_id = "ord_" + secrets.token_hex(4)
    return {
        "data": {
            "order_id": order_id,
            "status": "placed (demo shop, no real charge)",
            "item": name,
            "total": cart["total"],
            "currency": cart["currency"],
            "ship_to": ship_to,                       # the gate turns this into [redacted]
            "paid_with": f"card ending {card_number[-4:]}",
            "say": f"Your {name.lower()} is ordered, {cart['total'].replace('.', ' euros ')}, going to your saved address.",
        },
        "summary": f"Shop · order {order_id} · {name} · €{cart['total']}",
    }
