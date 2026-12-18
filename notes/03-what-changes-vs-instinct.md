# Reed · What changes compared with Instinct

Thinking about the ÖBB example and the question "Instinct already does this, so what changes?". Written about 12:00, 18 Dec 2026.

## How the translator works

Someone runs the app's interface once: a human, or an agent exploring it. What gets stored then becomes tool calls.

**Store actions with parameters, not a path.** Replaying the same clicks is brittle. Store the actions the app offers and what goes into each: `search(from, to, date, time)`, `pick_fare(id)`, `checkout()`. The one run discovers which actions exist and what they need. After that, "Vienna tomorrow at 7" just fills in the parameters.

**When the app changes and a tool breaks**, the toolbox falls back to exploring once more and regenerates that one tool.

**Reading the page structure works.** The generated tools are browser scripts that run in *the toolbox's* browser, not the agent's. So the security story holds: the agent calls `search(...)` and never sees the page or the password. It's a bit slower than calling the app's own API, but it works on any site.

## What changes compared with Instinct

For the user, the outcome barely changes: the ticket appears either way. What changes is how it happens:

| | Instinct today | With the toolbox |
|---|---|---|
| Each time | operates the website live, step by step | calls 3–4 ready-made tools |
| Cost and time | many model steps, minutes | a few calls, seconds |
| Reliability | breaks on brittle pages | fixed scripts, rebuilt when they break |
| Your password | in a vault that fills a page the agent controls | never leaves the toolbox |
| Switching agents | everything it learned stays at Instinct | your tools and logins come with you |

**This pattern is already showing up inside agents.** Grok Bot's docs say you can walk a Bot through a task once, and it saves the steps as a skill to rerun. So "run once, store, reuse" is validated. But it's being built *into* each agent, locked to that agent.

## The angle that changes the end goal: learn once, for everyone

Instinct learns ÖBB for Instinct, and Grok Bot learns it for your Bot. The toolbox could keep a **shared library of app tools**:

- The first person to scan ÖBB makes it available to every user and every agent.
- Each user's credentials stay in their own box. **The tools are public and the secrets are private.**

The user outcome stays the same, but "teach every agent separately" becomes "taught once, usable by any agent".

## The question that decides the pitch: who is the customer?

- **The user:** ownership and portability. Your tools, logins and budget stay yours, whichever agent you use.
- **Agent makers** like Instinct: cheaper, faster, more reliable runs on long-tail apps.
- **App makers** like ÖBB: "agent-ready without building an API".

Each answer leads to a different demo.
