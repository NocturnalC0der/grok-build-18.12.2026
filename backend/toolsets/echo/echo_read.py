async def run(args, ctx):
    return {"data": {"echo": args.get("message", "")}, "summary": f"echoed {len(args.get('message', ''))} chars"}
