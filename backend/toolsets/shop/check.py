"""Run the three shop tools against a fake ctx. No network, no charge.

From backend/: python3 toolsets/shop/check.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:          # the toolset's own helper package `shop` lives here
    sys.path.insert(0, str(_DIR))
_FORBIDDEN = {"card_number", "number", "pan", "cvc", "cvv", "password", "secret"}


class FakeCtx:
    def __init__(self) -> None:
        self.user_id = "user-test"
        self.page = None
        self.secret_calls = 0

    def session(self, host):
        return {"host": host}

    def secret(self, handle):           # after approval the toolbox resolves handles; test values only
        self.secret_calls += 1
        return {"addr:home": "Testgasse 1, 1010 Wien", "card:visa": "4242424242424242"}[handle]

    def fetch(self, *args, **kwargs):
        raise RuntimeError("the local harness does not call the network")


def _load(name: str):
    path = _DIR / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    manifest = json.loads((_DIR / "toolset.json").read_text(encoding="utf-8"))
    tools = {tool["name"]: tool for tool in manifest["tools"]}
    for name in ("shop_search", "shop_add_to_cart", "shop_checkout"):
        if name not in tools:
            print("fail")
            return 1
    checkout_props = set(tools["shop_checkout"]["input_schema"]["properties"])
    if _FORBIDDEN.intersection(checkout_props) or checkout_props != {"cart", "addr", "card"}:
        print("fail")
        return 1
    if tools["shop_checkout"]["class"] != "act":
        print("fail")
        return 1

    ctx = FakeCtx()
    search = _load("search.py").run({"query": "hoodie"}, ctx)
    products = search["data"]["products"]
    if len(products) != 1 or products[0]["price"] != "12.90" or products[0]["name"] != "Hoodie":
        print("fail")
        return 1

    added = _load("add_to_cart.py").run({"product_id": "hoodie"}, ctx)
    cart = added["data"]
    if cart.get("total") != "12.90" or not str(cart.get("cart_id", "")).startswith("cart_"):
        print("fail")
        return 1

    result = _load("checkout.py").run(
        {"cart": cart["cart_id"], "addr": "addr:home", "card": "card:visa"},
        ctx,
    )
    data = result["data"]
    if not str(data.get("order_id", "")).startswith("ord_") or ctx.secret_calls != 2:
        print("fail")
        return 1
    if "4242424242424242" in json.dumps(result) and data.get("paid_with") != "card ending 4242":
        print("fail")
        return 1

    print(f"shop_search {products[0]['name']} €{products[0]['price']}")
    print(f"shop_add_to_cart cart_id={cart['cart_id']} total=€{cart['total']}")
    print(f"shop_checkout order_id={data['order_id']} (the gate scrubs ship_to before the agent sees it)")
    print("pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
