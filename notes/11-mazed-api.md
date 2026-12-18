# 11 · Connecting a Mazed voice agent to the toolbox

18 Dec 2026, 16:05 · Roland. Mazed's docs are "coming soon" ([mazed.ai/docs](https://mazed.ai/docs)); its homepage lists
"Native Actions: API calls". So the toolbox offers **plain HTTP calls** next to MCP. If the Mazed canvas turns out to
support MCP, use `https://toolbox.rolandvan.com/mcp` with the same bearer token instead.

## One action per tool (in Mazed's Agent Canvas)

- **Method / URL:** `POST https://toolbox.rolandvan.com/agent/tools/<tool name>`
- **Header:** `Authorization: Bearer <agent token>` (ask Roland; issued per user on the server)
- **Body:** the tool's arguments as JSON
- **Speak:** the response field `say` (one sentence, prices as "12 euros 90", never a secret)

| Tool | Body example | Spoken answer (example) |
|---|---|---|
| `oebb_search_connections` | `{"from": "Wien Hbf", "to": "Salzburg Hbf", "datetime": "2026-12-19T09:00"}` | "Trains from Wien Hbf to Salzburg Hbf: 09:13 ICE 1216, arriving 12:00, 69 euros 40; …" |
| `oebb_select_fare` | `{"connection_id": "<from the search>"}` | "I found 3 fare options for that train." |
| `oebb_prepare_checkout` (needs approval) | `{"connection_id": "…", "offer_id": "…", "summary": "09:28 RJX 562 to Salzburg, 69.40 euros"}` | "I've sent the ÖBB prepare checkout to your approval page. Tell me when you've approved it." |
| `ticket_status` | `{"ticket_id": "<from the act call>"}` (or `GET /agent/tickets/<id>`) | "Done. …" / "You rejected that, so I didn't do it." |
| `vault_list` | `{}` | "You have 2 saved items: Home, Visa." |
| `shop_search`, `shop_add_to_cart`, `shop_checkout` | demo shop (fallback if ÖBB/Chrome is not available) | "Your hoodie is ordered, 12 euros 90, going to your saved address." |

- `GET /agent/tools` lists every tool with its input schema (`say` included).
- **Waiting for approval in one call:** add `?wait=20` to an act call (max 25 s). The call returns as soon as the ticket is
  approved and done, so the agent can say "Done …" without a second action. Without `wait` it answers at once.
- **No token / wrong token:** HTTP 401 with `say` "I'm not connected to your toolbox."

## What must be running for the ÖBB tools

The ÖBB tools run in the user's own Chrome through C's extension (ÖBB blocks servers). Chrome must be open with the
extension set to URL `https://toolbox.rolandvan.com` and the extension token (`deploy/gateway.sh tab-token` on Roland's Mac).
If Chrome is closed, the tool answers after about 40 s with "That didn't work: The browser extension did not answer…".

## Suggested voice flow for the demo

1. "Find me a train from Vienna to Salzburg tomorrow around nine." → `oebb_search_connections`
2. "Take the 9:28." → `oebb_select_fare`, then `oebb_prepare_checkout?wait=20` with a short `summary`
3. The approval web app shows the ticket → Approve → the agent says "Done …"
4. "What do you have saved for me?" → `vault_list` (labels only: the agent never hears the values)

Test it all: `python -m toolbox.smoke` (23 checks, MCP and HTTP).
