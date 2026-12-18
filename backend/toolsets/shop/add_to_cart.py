"""shop_add_to_cart. run(args, ctx) -> {data, summary}."""

from __future__ import annotations

from shop.carts import add


def run(args, ctx):
    if not isinstance(args, dict):
        raise ValueError("args must be an object")
    product_id = args.get("product_id")
    if not isinstance(product_id, str) or not product_id:
        raise ValueError("product_id is required")
    qty = args.get("qty", 1)
    cart = add(product_id, qty)
    return {
        "data": cart,
        "summary": f"Shop · cart {cart['cart_id']} · €{cart['total']}",
    }
