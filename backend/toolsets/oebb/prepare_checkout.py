"""oebb_prepare_checkout: an act. The gate runs it only after the user approved in the web app.

The extension's prepare_checkout is still a stub (branch C): it never pays and does not fill the cart yet.
"""


async def run(args, ctx):
    reply = await ctx.extension("prepare_checkout", {"connection_id": args["connection_id"], "offer_id": args["offer_id"]})
    stopped = bool((reply.get("result") or reply).get("stopped")) if isinstance(reply, dict) else True
    say = ("Approved. The ticket is reserved for you to pay on ÖBB's own page; I never pay."
           if reply.get("ok") and not stopped else
           "Approved. Putting it in the ÖBB cart is the next step we're building; payment always stays with you.")
    return {"data": {"extension_reply": reply, "say": say}, "summary": "ÖBB · checkout prepared (no payment)"}
