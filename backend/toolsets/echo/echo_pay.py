async def run(args, ctx):
    card_number = ctx.secret(args["card"])          # real value, stays inside the toolbox
    # A real tool would type card_number into the site's form here.
    return {
        "data": {"paid_eur": args["amount_eur"], "card_used": card_number},  # the scrubber must hide this
        "summary": f"paid {args['amount_eur']} EUR",
    }
