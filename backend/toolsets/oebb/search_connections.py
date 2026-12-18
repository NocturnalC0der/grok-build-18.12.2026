"""oebb_search_connections: runs in the user's ÖBB tab through the Chrome extension (branch C)."""
from _speak import euros, hhmm, who


async def run(args, ctx):
    job = {"from": args["from"], "to": args["to"], "datetime": args["datetime"]}
    if args.get("passengers"):
        job["passengers"] = args["passengers"]
    reply = await ctx.extension("search_connections", job)
    if not reply.get("ok"):
        raise RuntimeError(reply.get("error", "the ÖBB tab did not answer"))
    conns = reply.get("result") or []
    if not conns:
        return {"data": {"connections": [], "say": "I found no trains for that time."}, "summary": "ÖBB · no trains"}
    parts = [f"{hhmm(c['departure'])} {c['trains']}, arriving {hhmm(c['arrival'])}"
             + (f", {euros(c['price_eur'])}" if c.get("price_eur") is not None else "") for c in conns[:3]]
    say = f"Trains from {conns[0]['from']} to {conns[0]['to']}{who(args.get('passengers'))}: " + "; ".join(parts) + "."
    return {"data": {"connections": conns, "say": say},
            "summary": f"ÖBB · {len(conns)} trains · first {hhmm(conns[0]['departure'])}"}
