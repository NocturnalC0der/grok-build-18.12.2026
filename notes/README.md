# Notes: the agent toolbox

Our reasoning so far, from the morning of 18 Dec. The notes were written by Reed, Adam's AI assistant, so "you" in them means Adam.

## Start here

1. [01 · Instinct research](01-instinct-research.md): what Instinct does, how it stores credentials and payments, and when an agent truly needs the user's phone.
2. [02 · Overall take](02-overall-take.md): the verdict, "tools, not screens", the scope for six hours, and a possible split.
3. [03 · What changes compared with Instinct](03-what-changes-vs-instinct.md): how the translator works, what changes for the user, the shared-library angle, and who the customer is.
4. [04 · Architecture design](04-architecture-design.md) (Roland): the Grok bridge v2, one Hetzner VPS, one MCP URL with OAuth per user, Grok sees only handles (`addr:home`, `card:visa`), a browser worker fills real values after phone approval, cards via a tokenization provider; plus a cherry-picked demo script.
5. [05 · ÖBB walkthrough](05-walkthrough-oebb.drawio.png): teaching the toolbox ÖBB once by capture, then an agent buying a ticket through the tools.
6. [06 · Gmail walkthrough](06-walkthrough-gmail.drawio.png): the official-API case. No capture, Google's permission screen, and an email trying to inject instructions.
7. [07 · What generalises](07-what-generalises.drawio.png): the general two-phase flow, where things live, what's the same and different, and how it maps to the bridge design.
8. [08 · The three parts](08-three-parts.drawio.png): the main agent (not ours), the toolbox in the cloud, and the phone app. Who operates each, when it's used, what it stores, and what flows between them.
9. [09 · How tools talk to a site](09-how-tools-talk-to-a-site.md): the three ways a generated tool reaches a site without a model watching (hidden API, plain HTML, headless browser), and a two-minute check for which one a site needs.
10. [10 · Build plan and implementation](10-build-plan.md) (Roland): the contradictions in 01–09 and how they're resolved (secrets in the toolbox, not the phone), the architecture for today, the contracts, the work split for A, B, C and D (D: agent connection, auth, demo shop, security tests), the demo video built together at the end, the timeline and the fallbacks.

The diagrams are PNGs with the draw.io diagram embedded. Open them in draw.io (app.diagrams.net or the desktop app) to edit.

## Adam's starting thesis (from his brainstorming canvas)

**A cloud agent** (Instinct, Muse, any agent) → **our agent toolbox** → **the user's apps that need auth, money, or phone-only execution.**

The toolbox is owned by the user and reusable by any agent. It includes:

- **Auth tools**, with credentials hidden from the agent. The user configures where it can log in with a few clicks.
- **The translator**: point it at any app once (or periodically), and it creates a list of tools for the agent to use.
- **An agent wallet** (maybe v2): many already exist, so we could reuse the concept.

> The agent is your interface for everything. This box is the agent's interface for everything. You own the box, set the rules and the budget, and swap out the agent anytime. Secure, and no platform lock-in.
