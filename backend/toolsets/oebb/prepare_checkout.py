"""oebb_prepare_checkout: an act. The gate runs it only after the user approved in the web app.

The extension (branch C) puts the ticket into the ÖBB cart in the user's own ÖBB tab. It never pays.
"""
from _speak import euros


async def run(args, ctx):
    job = {k: args[k] for k in ("connection_id", "offer_id", "first_name", "last_name", "passengers") if args.get(k)}
    reply = await ctx.extension("prepare_checkout", job)
    if not reply.get("ok"):
        raise RuntimeError(reply.get("error", "the ÖBB tab did not answer"))
    res = reply.get("result") or {}
    if res.get("in_cart"):
        price = f", {euros(res['price_eur'])}" if res.get("price_eur") is not None else ""
        say = f"It's in your ÖBB cart for {res.get('passenger_name', 'you')}{price}. You pay on ÖBB's page."
        summary = f"ÖBB · in cart{price.replace(', ', ' · ')} · {res.get('passenger_name', '')}".rstrip(" ·")
    else:
        say = "Approved, but ÖBB did not put the ticket in the cart."
        summary = "ÖBB · cart step did not complete"
    return {"data": {**res, "say": say}, "summary": summary}
