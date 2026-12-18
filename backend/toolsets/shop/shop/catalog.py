"""One product. Field names for FrontG's page, when it exists.

id: hoodie
name: Hoodie
price: "12.90" (euros, two decimals, not a float)
currency: EUR
"""

from __future__ import annotations

HOODIE = {
    "id": "hoodie",
    "name": "Hoodie",
    "price": "12.90",
    "currency": "EUR",
}


def search(query: str = "") -> list[dict[str, str]]:
    text = (query or "").strip().lower()
    if text and text not in "hoodie" and "hoodie" not in text:
        return []
    return [dict(HOODIE)]


def get(product_id: str) -> dict[str, str] | None:
    if product_id == HOODIE["id"]:
        return dict(HOODIE)
    return None
