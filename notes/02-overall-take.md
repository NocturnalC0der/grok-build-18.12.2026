# Reed · Overall take on the Agent Toolbox

Based on your canvas, your brainstorm and the Instinct research. Written about 11:40, so it's built for a decision before 12:00.

## The verdict

**The thesis is strong, and the canvas already has the pitch line:** "The agent is your interface for everything. This box is the agent's interface for everything. You own the box." It's your Trainr instinct, all-in-one, applied one level down.

**The differentiator isn't any single piece. It's who owns the box.** Every piece already exists somewhere:
- Logins: Instinct's vault, 1Password's agent access.
- Payments: Stripe's one-time cards, which Instinct already uses, plus the card networks' own programs for agent payments.
- Turning websites into tools: browser-automation frameworks and tool generators.

But each lives inside one agent or one vendor. Yours is owned by the user, works with any agent, and lets you swap the agent. That's the same argument as owning your email instead of renting it.

## The story that ties it together: tools, not screens

The research gave you a better argument than convenience. An agent that works through screens:
- **is slow and expensive:** every click is a model step.
- **breaks on brittle interfaces:** CAPTCHAs, checkout pages, app-only flows.
- **is a security risk:** the Instinct report shows a secret filled into a page the agent controls can be read back out.

The toolbox fixes all three at once. The translator turns an app into tools, and those tools handle the login on the server, so the agent only ever sees function calls and results. **Auth and the translator are one idea, not two features:** the tools are the security boundary. Lead with that.

## Scope for six hours: one hero, two supporting pieces

All-in-one is the vision. Building three products in six hours is how teams end up demoing none of them.

| Piece | Today | Why |
|---|---|---|
| **Translator** (app → tools) | **The hero.** One app, ÖBB, done properly | The novel part, and the most visual |
| **Auth** (credentials hidden from the agent) | Minimal: the ÖBB login stored in the toolbox and used only inside the tools | The core of the security story, and it's small |
| **Wallet** | Mentioned, not built, as on your canvas | Exists elsewhere, and real money is off-limits in a demo anyway |

If someone wants the crypto challenge (€500), the wallet is the piece that could target it. Only take that on if it doesn't take people off the hero.

## How "scan once" could work, from most to least feasible today

1. **Record one human run and read the network traffic.** Modern booking sites are often web apps that call their own JSON APIs. A model reads the recorded calls and generates typed tools (`search_connections`, `select_fare`, `add_to_cart`) that call those APIs directly. This is fast, cheap and very convincing. Check on site whether the ÖBB shop works this way.
2. **Read the page structure and generate browser scripts** for each action. This works when there's no clean API underneath. It's slower, but still a fixed script rather than a model clicking around.
3. **Live screen operation**, the way Instinct works. Don't build this. It's the baseline you beat.

**The demo metric that sells it:** run the same task twice, once by screen and once with the generated tools, and show steps, time and cost side by side. "40 model steps and 3 minutes" versus "4 tool calls and 5 seconds" is something a judge remembers. These numbers are placeholders: measure your own.

## The customer agent for the demo

Instinct accepts no outside tools, so it stays in the story only. For the live demo:
- **A Mazed voice agent:** the user speaks and the agent calls your tools over MCP. It hits your "user just inputs by voice" idea and the €1,000 Mazed challenge.
- **Or Grok Bot**, the closest thing here to Instinct, once credits unlock it.

## A possible split (suggestion, the team decides)

| Person | Piece |
|---|---|
| Roland | Auth broker. It's his idea, and it's well defined |
| Moritz | Translator: recording and generating the tools |
| Bilal | Agent side: the Mazed or Grok agent, and the prompts that turn recordings into tools |
| Adam | Lead: the story, the demo and the contract between the pieces, plus LeadG |

## Risks to say out loud at 12:00

- **ÖBB's terms of service.** Automating its private APIs is a grey area. Use your own account, and never complete a real purchase in the demo: stop at "ready to pay".
- **Scope creep from "all-in-one".** Write the three-row table above on the whiteboard and keep coming back to it.
- **The demo depends on ÖBB staying reachable from the venue.** Record a fallback run early.
