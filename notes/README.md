# Notes: the agent toolbox

Our reasoning so far, from the morning of 18 Dec. The notes were written by Reed, Adam's AI assistant, so "you" in them means Adam.

## Start here

1. [01 · Instinct research](01-instinct-research.md): what Instinct does, how it stores credentials and payments, and when an agent truly needs the user's phone.
2. [02 · Overall take](02-overall-take.md): the verdict, "tools, not screens", the scope for six hours, and a possible split.
3. [03 · What changes compared with Instinct](03-what-changes-vs-instinct.md): how the translator works, what changes for the user, the shared-library angle, and who the customer is.
4. [04 · Architecture design](04-architecture-design.md) (Roland): the Grok bridge, a cloud MCP server with ticket approval on the phone; what Grok supports, the requirements, and open questions, from Grok's official docs.

## Adam's starting thesis (from his brainstorming canvas)

**A cloud agent** (Instinct, Muse, any agent) → **our agent toolbox** → **the user's apps that need auth, money, or phone-only execution.**

The toolbox is owned by the user and reusable by any agent. It includes:

- **Auth tools**, with credentials hidden from the agent. The user configures where it can log in with a few clicks.
- **The translator**: point it at any app once (or periodically), and it creates a list of tools for the agent to use.
- **An agent wallet** (maybe v2): many already exist, so we could reuse the concept.

> The agent is your interface for everything. This box is the agent's interface for everything. You own the box, set the rules and the budget, and swap out the agent anytime. Secure, and no platform lock-in.
