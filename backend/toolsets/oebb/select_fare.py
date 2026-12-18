"""oebb_select_fare: fares for one connection, via the extension (branch C)."""


async def run(args, ctx):
    reply = await ctx.extension("select_fare", {"connection_id": args["connection_id"]})
    if not reply.get("ok"):
        raise RuntimeError(reply.get("error", "the ÖBB tab did not answer"))
    res = reply.get("result") or {}
    n = len(res.get("offer_sections") or [])
    return {"data": {**res, "say": f"I found {n} fare options for that train." if n else "No fares were offered for that train."},
            "summary": f"ÖBB · {n} fare options"}
