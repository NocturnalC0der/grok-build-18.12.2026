# Grok bridge – architecture design (v2, user vault)

18 Dec 2026 · Roland. Proposal, not decided. Facts checked 18 Dec 2026 (sources at the end).

Each user gets a private vault behind one shared MCP URL. Grok works with handles such as `card:visa`, and the bridge puts the real values into the target form only after the user approves on the phone.

## Decisions

The idea holds with two changes: one shared URL instead of one per user, and no raw card numbers on our VPS.

| Step of the idea | Decision | Why |
| --- | --- | --- |
| Host on a Hetzner VPS (CX23) | Yes, one VPS for all users | 2 vCPU / 4 GB / 40 GB is enough for the bridge, the database and one headless browser. CX23 shows as unavailable today; see Hosting. |
| Phone app → login → "VPS space created" | A **tenant** row plus an encrypted vault per user, not a VM or container per user | Isolation comes from the user id on every row and a separate data key per user; a VM per user costs money and minutes per sign-up. |
| Unique public URL per user | **One URL** (`https://bridge.<domain>/mcp`); the token says who the user is | The MCP auth spec binds tokens to the server's URL and lets it validate whose token it is. One URL needs no DNS per user. Per-user URL stays the fallback (Open questions). |
| User authenticates once so Grok Bot can use it | OAuth 2.1 login when the connector is added in Grok; demo fallback: a per-user API key | The spec requires OAuth 2.1 with PKCE and protected-resource metadata; Grok's docs say OAuth or API keys are completed in Grok but give no details. |
| Grok gets a token to enter data (address, card) but never sees it | Grok sees **handles** (`addr:home`, `card:visa`) and masked labels; the bridge substitutes real values inside its own browser, only for approved sites | Same pattern as the card-vault vendors: the agent handles tokens, a proxy or injector reveals the value only to an allowed host. |
| Card details stored encrypted | Card numbers go to a **tokenization provider** (Stripe or Evervault), never to our VPS | Holding raw card numbers puts the VPS in PCI scope; Evervault says its Browser Tokens keep the agent and backend out of PCI scope. Address and other profile data can live in our vault. |

## Architecture

![Grok sees handles; real values reach the shop only after the phone approves](04-architecture-diagram.png)

Grok talks only to the MCP endpoint; vault values flow down to the browser worker and out to the shop, never back up to Grok.

## User journey

From download to first purchase the user signs in twice: once in our phone app, once when Grok adds the connector.

1. **Sign up in the phone app.** The bridge creates the tenant: user id, a fresh data key, an empty vault, and a device key for approvals.
2. **Fill the vault.** The user enters a home address and other profile fields; they are encrypted with the user's data key. The card is entered in the payment provider's own form (Stripe Payment Element or Evervault), so our app receives only a token.
3. **Connect Grok.** In Grok (grok.com/connectors → Custom, or Grok Bot) the user enters the one bridge URL. Grok gets a 401 with the metadata link, opens our login page, the user signs in and approves the scopes (`profile:use`, `pay:request`). Grok stores the resulting token; it identifies the user on every call.
4. **Grok works.** Grok lists the vault with `vault_list` and sees only handles and masks: `addr:home` → "Home, Vienna 10xx", `card:visa` → "Visa •••• 4242". It calls `checkout_fill` with the shop URL and handles.
5. **Approve on the phone.** The bridge creates a ticket: shop host, amount, which handles go where. The phone shows it; the user taps Approve (signed with the device key).
6. **Fill and pay.** The browser worker opens the shop, puts the real address into the form and the card token through the provider, submits, and returns a redacted result to Grok: "Order 1042 placed, €12.90".

## How Grok fills data without seeing it

Grok only ever holds handles; real values exist in decrypted form only inside the browser worker, for one approved ticket, on one allowed host.

**Bridge tools (MCP):**

| Tool | Class | What Grok gets back |
| --- | --- | --- |
| `vault_list` | read | Handles, labels, masked values; never plaintext |
| `web_read` | read | Page text from the scraping API (Apify or Olostep) |
| `checkout_fill(url, fields)` | act → ticket | Ticket id at once; later a redacted result |
| `ticket_status(id)` | read | waiting / approved / rejected / done + redacted result |

**Rules in the worker:** a handle is resolved only for the host named in the approved ticket; the hash of tool + arguments must match the approval; screenshots and page text sent back to Grok are scrubbed of every vault value; the decrypted value is dropped when the ticket ends.

**Card options, best first for a real product:**

| Option | How the agent avoids the card | Raw card on our VPS | Usable today |
| --- | --- | --- | --- |
| [Evervault Browser Tokens](https://docs.evervault.com/browser-tokens) | Format-preserving tokens (Luhn-valid, same BIN and length) in the form; Evervault's proxy swaps in the real number only for allowed hosts | No, if we store only Evervault-encrypted data | Sandbox apps mentioned; signup and cost not stated |
| [Stripe Issuing + Shared Payment Tokens](https://docs.stripe.com/issuing/agents/programmatic-checkout) | A virtual card with spend limits; a token scoped to one seller, amount and expiry | No ("without processing the card number or CVC") | Private preview; only for sellers on a Stripe-backed protocol |
| [Stripe Shared Payment Tokens](https://docs.stripe.com/agentic-commerce/concepts/shared-payment-tokens.md?agent-seller=agent) | Card captured in Stripe's Payment Element; server gets only a PaymentMethod id | No | Preview terms; AT and DE listed; test seller profile exists |
| Our own encryption of real cards | Decrypt in the worker and type it | **Yes – PCI scope** | Not for real cards; fine for Stripe test cards in the demo |

## Hosting on Hetzner

One cost-optimized VPS runs everything; CX23 is the right size, but Hetzner's page shows it as unavailable on 18 Dec 2026.

- **CX23:** 2 vCPU, 4 GB RAM, 40 GB NVMe, 20 TB traffic, €5.99/month excl. VAT incl. IPv4; locations NBG1, HEL1; status "not available" ([Hetzner](https://www.hetzner.com/cloud/cost-optimized/)). Fallback: the next size that the Hetzner Console offers today.
- **On the box:** Caddy (HTTPS, automatic certificates) → bridge app (MCP endpoint, OAuth server, ticket API) → Postgres or SQLite → one Playwright browser worker.
- **Keys:** the master key comes from an environment file readable only by the service user; each tenant's data key is wrapped by it (envelope encryption). Hetzner offers no key service, so this file is the weak point; v2 moves unwrapping to the phone (Open questions).
- **Firewall:** only 443 (and 22 from our IPs) open.

## Cherry-picked demo

Yes, cherry-pick: one scripted purchase on a shop we control, in Stripe test mode, shown side by side with what Grok saw.

**Script (about 3 minutes):**

1. Phone app: sign up, add "Home" address and a Stripe test card (4242 …) through Stripe's form.
2. Grok: add the bridge as a custom connector, sign in once.
3. Ask Grok: "Order the Grok Build hoodie from demo-shop and send it to my home address, pay with my Visa."
4. Grok calls `web_read` on the shop, then `checkout_fill` with `addr:home` and `card:visa`.
5. Phone buzzes: "demo-shop.<domain> · €12.90 · Visa •••• 4242 · ship to Home". Tap Approve.
6. The screen shows the shop's confirmation and Stripe's test dashboard with the payment.
7. Closing shot: the bridge log, two columns: **what Grok sent** (handles only) and **what the shop received** (real address).

**What we control or fake:**

- The shop is ours: a one-page checkout with Stripe test mode, so the form is stable and no real money moves.
- One tenant prepared in advance; live sign-up only if time allows.
- If Grok's custom-connector OAuth does not work on the day, the connector uses a per-user API key; we say so on stage.
- No real card, no real merchant, no real personal data on stage.

## Open questions and risks

- [ ] Does Grok's custom connector run the full OAuth flow (401 → metadata → login)? Grok's docs only say OAuth or API keys are "completed in Grok". Test first, before building the login.
- [ ] Does Grok Bot use the same connector as grok.com, and does it keep the token?
- [ ] One URL vs one per user: the MCP spec neither requires nor forbids either; if Grok cannot hold per-user OAuth, use `https://bridge.<domain>/u/<random-id>/mcp` with an API key.
- [ ] Key custody v2: the phone holds the unwrap key and releases it per approved ticket, so a stolen VPS disk reveals nothing.
- Risk: a scraped shop page can carry prompt injection; the worker never follows page text, and only the approved host gets vault values.
- Risk: real cards need a provider contract (Evervault or Stripe preview access) before launch.
- Rule from the spec: the bridge must not forward Grok's token to other APIs; it uses its own credentials upstream.

## Sources

Read 18 Dec 2026:

- [MCP authorization, spec 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization.md): OAuth 2.1, PKCE S256, RFC 9728 metadata, RFC 8707 resource binding
- [MCP client registration](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration.md): Client ID Metadata Documents preferred, DCR deprecated
- [MCP security considerations](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/security-considerations.md): no token passthrough
- [Grok connectors](https://docs.grok.com/grok/connectors.md), [custom MCP tunneling](https://docs.grok.com/grok/connectors/custom-mcp-tunneling), [connector management](https://docs.grok.com/grok/connector-management)
- [Hetzner cost-optimized cloud](https://www.hetzner.com/cloud/cost-optimized/)
- [Evervault Browser Tokens](https://docs.evervault.com/browser-tokens)
- [Stripe Issuing for agents](https://docs.stripe.com/issuing/agents/programmatic-checkout), [Shared Payment Tokens](https://docs.stripe.com/agentic-commerce/concepts/shared-payment-tokens.md?agent-seller=agent), [Giving agents the ability to pay](https://stripe.com/blog/giving-agents-the-ability-to-pay)
- [VGS agentic commerce toolkit](https://www.verygoodsecurity.com/blog/posts/vgs-announces-agentic-commerce-payments-toolkit)
- v1 of this note (single-user bridge requirements): git history of this file, commit 42d8103
