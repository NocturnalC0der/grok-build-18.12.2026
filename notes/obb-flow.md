# ÖBB ticket shop – API flow (from recording, 18 Dec 2026)

All calls go to `https://shop.oebbtickets.at`. Responses are JSON.
Found from a HAR recording: search Vienna → Salzburg, pick a train, go towards checkout.
No secret values are in this file.

## Session (needed before anything else)
1. `GET /api/domain/v1/anonymousToken` → `access_token`, `expires_in`, `refresh_token`.
   **Anonymous: no ÖBB login is needed to search.**
2. `POST /api/sessions/v1` with body `{}` → session info (`sessionId`, `supportId`, …).
3. Every later call sends the token in an `accesstoken` header (plus `channel`, `clientid`, `clientversion`, `lang`, `x-ts-supportid`).

## Tools for the ÖBB toolset

| Tool | Kind | Calls |
|---|---|---|
| `search_connections(from, to, datetime)` | read | `GET /api/hafas/v1/stations` (name → station number) → `POST /api/offer/v2/travelActions` (from, to, datetime → `travelActionId`) → `POST /api/hafas/v4/timetable` (→ `connections`) → `GET /api/offer/v1/prices` (→ `offers` with price per `connectionId`) |
| `select_fare(connection_id)` | read | `POST /api/offer/v6/offers` with `selection.connectionId` → `offerSections` (class, `offerId`) |
| `prepare_checkout(connection_id, offer_id, passenger)` | act | `POST /api/order/v5/shoppingCart` with `selection` + `passengers`. **Needs the passenger's name** (got error 3015 `nameRequired` without it). Stop after this. |
| `pay` | act | Not called. Stops at the provider's payment page. |
| `get_ticket` | read | Stub for today. |

Optional: `POST /api/offer/v1/extras` (seat reservations, extras) between select_fare and checkout.

## Risks
- **Cloudflare bot protection:** the site calls `cdn-cgi/challenge-platform`, and the session flow includes `POST /api/domain/v1/fingerprint`. Calls from a server may be blocked. Test a plain HTTP replay of `search_connections` first; if blocked, run the tools in a real browser (Playwright).
- The token expires (`expires_in`), so the toolbox must fetch a new one or use `refresh_token`.
- HAR files contain tokens: keep them in `recordings/` (git-ignored), never in the repo.
