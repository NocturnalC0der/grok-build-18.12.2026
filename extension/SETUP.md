# ÖBB extension: setup on a demo laptop (Mac or Windows, about 3 minutes)

The extension runs the toolbox's ÖBB tools inside this laptop's own Chrome, in an ÖBB tab. ÖBB blocks
servers, so the trains come from here. **Only one laptop at a time**: whichever extension asks first gets the job,
so switch the extension off on every other laptop (chrome://extensions → toggle off).

## 1. Get the code
Either `git clone git@github.com:NocturnalC0der/grok-build-18.12.2026.git && git -C grok-build-18.12.2026 switch demo-extension`
or on GitHub: branch `demo-extension` → Code → Download ZIP → unzip. You only need the `extension/` folder.

## 2. Install in Chrome
1. Open `chrome://extensions`, switch on **Developer mode** (top right).
2. **Load unpacked** → choose the `extension` folder (the one with `manifest.json`).
3. Pin it: puzzle icon → pin "Agent Toolbox".

## 3. Connect
1. Ask Roland for the **extension token** (he prints it with `deploy/gateway.sh tab-token`). Never put it in git or chat.
2. Click the extension icon. URL is already `https://toolbox.rolandvan.com`. Paste the token → **Save**.
   It should say "Saved. Keep Chrome open".
3. Open `https://shop.oebbtickets.at` in a tab. If ÖBB shows a check, click it yourself. Leave the tab and Chrome open.

## 4. Test
You need an **agent token**: sign in at https://toolbox.rolandvan.com (demo@toolbox.local, password from Roland)
→ Agents → Create agent token → copy. Then from the `extension` folder:
- Mac: `./test.sh`
- Windows (PowerShell): `powershell -ExecutionPolicy Bypass -File .\test.ps1`

Expected after about 10 s: `done | Trains from Wien Hbf ... to Salzburg Hbf: 09:13 ICE 1216, arriving 12:00, 69 euros 40; ...`
If it says the extension did not answer: Chrome closed, wrong token, or another laptop's extension took the job.

## Tools the agent can call (search live-tested 18 Dec 16:52; cart step from branch C, 17:15)
| Tool | What | Body |
|---|---|---|
| `oebb_search_connections` | trains + prices | `{"from":"Wien Hbf","to":"Salzburg Hbf","datetime":"2026-12-19T09:00","passengers":{"adults":2}}` |
| `oebb_select_fare` | fares for one train | `{"connection_id":"<from the search>"}` |
| `oebb_prepare_checkout` | after approval in the web app: puts the ticket in the ÖBB cart of this Chrome. Never pays | `{"connection_id":"…","offer_id":"…","passengers":{"adults":2},"first_name":"Max","last_name":"Mustermann"}` |

`passengers` is optional (default 1 adult). `children_ages` (e.g. `[7]`) is sent as ÖBB type CHILD; not confirmed by ÖBB yet.
After the cart step, open the cart on the ÖBB tab (cart icon) to see the ticket and pay yourself.

HTTP: `POST https://toolbox.rolandvan.com/agent/tools/<tool>` with header `Authorization: Bearer <agent token>`
(see `notes/11-mazed-api.md`).

## After the demo
Remove the extension (chrome://extensions → Remove). It has access to all sites (`<all_urls>`).
