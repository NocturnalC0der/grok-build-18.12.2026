"""oebb_select_fare: fares for one connection, via the extension (branch C)."""


async def run(args, ctx):
    job = {"connection_id": args["connection_id"]}
    if args.get("passengers"):
        job["passengers"] = args["passengers"]
    reply = await ctx.extension("select_fare", job)
    if not reply.get("ok"):
        raise RuntimeError(reply.get("error", "the ÖBB tab did not answer"))
    res = reply.get("result") or {}
    n = len(res.get("offer_sections") or [])
    return {"data": {**res, "say": "I have the fares for that train." if n else "No fares were offered for that train."},
            "summary": f"ÖBB · {n} fare options"}
