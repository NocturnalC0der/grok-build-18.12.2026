# Grok bridge – architecture design and requirements

18 Dec 2026 · Roland. Built only from Grok's official docs (read 18 Dec 2026). Living copy: the Claude Doc "Grok bridge – requirements".

## Purpose and scope

The bridge is one cloud-hosted MCP server that Grok Bot and the Grok apps use as a custom connector. Behind it sit our tools: web scraping, a spending wallet, and more later. Every call that spends, sends, deletes or publishes waits for the owner's approval on the phone.

In scope for the hackathon: the MCP endpoint, two tool groups (scraping, wallet), the approval queue, and a phone page to approve. Out of scope: tools that run on the owner's own laptop or phone, multi-user accounts, production hosting.

## What Grok supports

Grok reaches outside tools in five documented ways; only a public MCP URL works for both Grok Bot and the Grok apps. The docs pages carry no dates.

| Way | Who runs the tool | Format | Fit for the bridge | Source |
| --- | --- | --- | --- | --- |
| Custom connector (grok.com/connectors → New Connector → Custom) | Grok servers call our MCP server | MCP server URL; must be reachable over the public internet | **Main path** | [Connectors](https://docs.grok.com/grok/connectors.md) |
| Grok Bot connectors and MCP | Grok Bot's own cloud computer | MCP servers, plugins and skills; admins can add custom connectors through MCP servers | **Main path** | [Grok Bot 101](https://grok.com/guides/bot/grok-bot-101), [Grok Bot for admins](https://grok.com/guides/bot/grok-bot-for-admins) |
| Remote MCP in the API (`{"type":"mcp", ...}`) | Grok servers call our MCP server | Streamable HTTP or SSE only | Same server, for our own test client | [Remote MCP](https://docs.grok.com/developers/tools/remote-mcp.md) |
| Function calling (Responses API) | Our own program | JSON schema functions | Not needed for the bridge | [Function calling](https://docs.grok.com/developers/tools/function-calling) |
| Voice agent (`wss://api.grok.com/v1/realtime`) | `mcp`: Grok servers; `function`: our client | Tools `mcp`, `function`, `web_search`, `x_search`, `file_search` | Optional voice front end | [Voice agent](https://docs.grok.com/developers/model-capabilities/audio/voice-agent) |

Two facts shape the design. Grok refuses localhost and private addresses ([tunneling](https://docs.grok.com/grok/connectors/custom-mcp-tunneling)), so the bridge runs in the cloud. Remote MCP does not support `require_approval` ([remote MCP](https://docs.grok.com/developers/tools/remote-mcp.md)), so approval must live inside the bridge.

## Architecture

![Grok reaches tools only through the bridge; act calls wait for the phone](04-architecture-diagram.png)

Read tools pass straight to the scraping API; act tools stop in the ticket queue until the owner approves on the phone, and only then reach the wallet.

## Functional requirements

The bridge must expose its tools over MCP, hold risky calls as tickets, and let the owner decide each ticket from the phone.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-1 | Expose one MCP endpoint that lists all bridge tools with name, description and JSON input schema. | Must |
| FR-2 | Scraping tools: fetch a page as Markdown, search the web, crawl a site, each forwarded to an existing scraping API (Apify or Olostep). | Must |
| FR-3 | Wallet tools: read balance, read the spend log, pay for a call. Testnet funds only during the hackathon. | Must |
| FR-4 | Every tool is classed `read` (runs at once) or `act` (spends, sends, deletes, publishes). | Must |
| FR-5 | An `act` call becomes a ticket: the bridge stores it, notifies the owner, and returns "waiting for approval" with a ticket id. | Must |
| FR-6 | A status tool lets Grok ask for a ticket's result by id. | Must |
| FR-7 | Phone page: list open tickets with tool, arguments, cost, and caller; Approve or Reject each one. | Must |
| FR-8 | A daily budget; a call over the budget is rejected without a ticket. | Must |
| FR-9 | Log every call: time, tool, arguments, result size, cost, decision. | Must |
| FR-10 | Add a new tool group by config, without changing the MCP layer. | Should |
| FR-11 | Push notification for new tickets (phone). | Should |
| FR-12 | Voice front end through the Grok voice agent with the bridge as an `mcp` tool. | Could |

## Interface requirements (MCP endpoint)

The endpoint must be a public HTTPS URL speaking Streamable HTTP, with Bearer-token auth. Each line traces to the official docs.

| ID | Requirement | Why (source) |
| --- | --- | --- |
| IR-1 | Public HTTPS URL, no localhost or private address. | Custom connectors need a server "reachable over the public internet"; private ranges are refused ([connectors](https://docs.grok.com/grok/connectors.md), [tunneling](https://docs.grok.com/grok/connectors/custom-mcp-tunneling)). |
| IR-2 | Transport: Streamable HTTP (SSE only as fallback). | Remote MCP supports only Streaming HTTP and SSE; Cloudflare quick tunnels do not carry SSE ([remote MCP](https://docs.grok.com/developers/tools/remote-mcp.md), [tunneling](https://docs.grok.com/grok/connectors/custom-mcp-tunneling)). |
| IR-3 | Auth: accept `Authorization: Bearer <token>`; reject calls without it. | The API's `authorization` parameter is sent in the Authorization header; extra `headers` are also possible ([remote MCP](https://docs.grok.com/developers/tools/remote-mcp.md)). |
| IR-4 | Stable URL for the whole demo (named tunnel or hosted service). | Free tunnel URLs change on restart, and the connector must then be removed and added again ([tunneling](https://docs.grok.com/grok/connectors/custom-mcp-tunneling)). |
| IR-5 | Few tools with short descriptions; support a subset via `allowed_tools`. | Without `allowed_tools` all tool definitions go into the model's context ([remote MCP](https://docs.grok.com/developers/tools/remote-mcp.md)). |
| IR-6 | Unique, stable tool names, prefixed by group (`scrape_`, `wallet_`, `ticket_`). | Grok discovers the tools the server exposes and offers them in chat ([connectors](https://docs.grok.com/grok/connectors.md)). |
| IR-7 | Return a result quickly; long jobs return a ticket id at once and finish later (FR-5, FR-6). | Design choice: no timeout is documented, so we do not rely on a long one. |

## Security and approval requirements

Grok gives the bridge no approval step of its own, so the bridge must hold every risky call until the owner decides. Grok Bot's own reviewer and "Ask first" rules ([Grok Bot 101](https://grok.com/guides/bot/grok-bot-101), [for admins](https://grok.com/guides/bot/grok-bot-for-admins)) are an extra layer, not a replacement.

| ID | Requirement |
| --- | --- |
| SR-1 | The approval decision is made only on the phone page, never by an MCP tool call. Grok cannot approve its own ticket. |
| SR-2 | A ticket stores a hash of the exact tool and arguments; the call runs only if the approved hash matches. |
| SR-3 | The bridge's provider keys (scraping API, wallet) live in the host's secret store and never appear in tool results, logs or tickets. |
| SR-4 | The MCP Bearer token and the phone-page login are separate secrets. |
| SR-5 | Scraped pages are untrusted data: returned as text, never followed as instructions by the bridge. |
| SR-6 | Wallet uses testnet funds in the demo; a hard per-call and per-day cap is enforced in the bridge. |
| SR-7 | Rejected and expired tickets never run; a ticket expires after a set time. |
| SR-8 | One connected bot can reach everything the bridge exposes, so expose only tools meant for that bot. The guide warns that a site logged into by one bot is reachable by every other bot ([Grok Bot 101](https://grok.com/guides/bot/grok-bot-101)). |

## Non-functional requirements

- **Build time:** buildable by a team of up to 4 within the 6-hour build window (12:00–18:00).
- **Hosting:** one small cloud service with HTTPS; no state that a restart loses except open tickets older than their expiry.
- **Latency:** `read` tools answer within the scraping API's own time plus little overhead; `act` tools answer at once with a ticket id.
- **Tool count:** about 10 tools or fewer, to keep Grok's context small (IR-5). The API allows up to 1,000 function tools per request ([function calling](https://docs.grok.com/developers/tools/function-calling)), but the bridge does not need many.
- **Observability:** the call log (FR-9) is visible on the phone page for the demo.
- **Portability:** the MCP layer does not depend on Grok; any MCP client with Streamable HTTP can use it.

## Constraints, gaps, open questions

The official docs leave four points open that the build must test on the day.

- [ ] Does Grok Bot reach a custom MCP URL the same way as grok.com connectors? The guides say it supports MCP servers and that admins add custom connectors, but give no steps.
- [ ] Which auth does the custom-connector dialog accept (Bearer header, OAuth)? The connectors page only says "complete any required authentication".
- [ ] How long does Grok wait for a tool result? No timeout is documented.
- [ ] Does Grok poll a ticket with the status tool by itself, or must the user ask? Test with a real ticket.

Known limits from the docs: no stdio transport for Grok; `require_approval` and `connector_id` unsupported; remote MCP not listed for Chat Completions ([remote MCP](https://docs.grok.com/developers/tools/remote-mcp.md)). The connector catalog page returned 404 on 18 Dec 2026.

## Sources

Official pages, read 18 Dec 2026 (docs.x.ai redirects to docs.grok.com):

- [Tools overview](https://docs.grok.com/developers/tools/overview.md)
- [Remote MCP tools](https://docs.grok.com/developers/tools/remote-mcp.md)
- [Function calling](https://docs.grok.com/developers/tools/function-calling)
- [Voice agent](https://docs.grok.com/developers/model-capabilities/audio/voice-agent)
- [Connectors](https://docs.grok.com/grok/connectors.md)
- [Custom MCP tunneling](https://docs.grok.com/grok/connectors/custom-mcp-tunneling)
- [Connector management](https://docs.grok.com/grok/connector-management)
- [Grok connectors announcement (2026-05-06)](https://grok.com/news/grok-connectors)
- [Grok Bot product page](https://grok.com/product/bot)
- [Grok Bot 101](https://grok.com/guides/bot/grok-bot-101)
- [Grok Bot for admins](https://grok.com/guides/bot/grok-bot-for-admins)
- [Grok Bot for support](https://grok.com/guides/bot/grok-bot-for-support)
