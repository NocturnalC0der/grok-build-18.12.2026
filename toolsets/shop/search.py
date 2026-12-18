"""shop_search. run(args, ctx) -> {data, summary}."""

from __future__ import annotations

from shop.catalog import search


def run(args, ctx):
    query = ""
    if isinstance(args, dict):
        query = str(args.get("query") or "")
    products = search(query)
    if not products:
        return {"data": {"products": []}, "summary": "Shop · no matches"}
    first = products[0]
    return {
        "data": {"products": products},
        "summary": f"Shop · {first['name']} · €{first['price']}",
    }
