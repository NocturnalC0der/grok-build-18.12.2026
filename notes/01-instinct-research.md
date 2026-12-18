# Research · Instinct

Quick research by Reed, 18 Dec 2026, ~11:00. Sources are mostly third-party reviews from 2026 plus TechCrunch. Instinct publishes little itself, so treat the details as a snapshot.

## What it is

- **A personal agent with no app.** You text it (iMessage, WhatsApp), call it, or email it. Email addresses at `mail.instinct.com` started in September 2026.
- **It has its own phone number and its own computer**, and it uses both "the way a person would". So it works apps and websites through their screens.
- **Invite-only**, with sign-in by phone number. No public price (free during testing, per Fortune).
- **Group chats** since October 2026, even for friends without an account (TechCrunch).

## What it can do

- **Google Workspace:** Calendar, Gmail, Drive, Docs, Sheets, Slides and Tasks. Microsoft 365 isn't listed.
- **Browse and use websites** on its own computer.
- **Pay for things** with payment methods you give it, within an amount you approve.

## What it can't do, or does badly

- **No developer API, SDK, docs, or MCP.** There is no public way to give Instinct new tools.
- **It breaks on hostile interfaces:** apps that only exist on phones, brittle checkout pages, CAPTCHAs, two-factor steps. These are exactly the "inaccessible apps".
- **Safety and consent are uneven.** Testers report an email it sent without confirmation and a successful prompt-injection attack. Its own announcement says it always asks permission. The reviews describe it acting on its own.
- **Training on your data is on by default** (you can opt out).

## What this means for our idea

1. **The pain is real.** An agent that works apps through their screens fails on the same things a stranger would: brittle flows, apps that only exist on phones, checkout steps. "Scan an app once, give the agent a reliable menu of tools" goes straight at that.
2. **Instinct can't be the customer today.** It accepts no outside tools. The customer has to be an agent that does: anything that speaks MCP. At this event that's **Grok Bot** (it has its own cloud computer, like Instinct, and supports any MCP or API), **Mazed** (MCP-native voice agents, which covers "the user just speaks"), and Grok Build.
3. **The pitch keeps Instinct as the story:** "Instinct-style agents use apps the human way and break. We turn any app into tools that any agent can call."
4. **Roland's idea fits in.** Generated tools for a ticket shop need the user's login. A key and credential manager for agents is the piece that lets the agent sign in without seeing the password.

## Adams' questions:
1. Where does instinct store all the credentials (eg. bank account), and data (eg. passport) it needs for  making transactions and booking flights.
2. If it runs in its own computer, the set of tasks that would be painful because they are done on a phone, reduces.  it doesn't have to operate apps on the phone because it can just order through the web.  the real pain would probably be if it needed to operate an app that only existed on the phone, with locked screen and no way for it to do the task in its cloud computer. In which cases would instinct absolutely need to use a an app only on a user's phone?

## Reed's answers

### 1. Where does Instinct keep credentials and personal data?

**In its own vault, inside Instinct.** It already has most of what you're planning, built in:

- **Logins:** a credential vault that fills passwords (and one-time codes, if you store the key) into forms, so they never pass through the chat. Instinct has also announced a 1Password collaboration, so credentials can come from a separate vault.
- **Payments:** one-time virtual cards through Link, Stripe's wallet. Each card is authorised for one amount and funded by a card or bank account saved in the wallet. Instinct says the model never sees the raw card number.
- **Bank accounts:** nothing specific. One teardown notes that banks block exactly this, an agent signing in as you.
- **Passport and ID documents:** no source covers it.

**The finding that matters most for you:** a security firm reports a tester who put a fake card in Instinct's vault. When challenged, the agent said it could read the card number and passwords back in plain text by running JavaScript on the web page. Another tester couldn't reproduce this, so it's unproven. But the weakness is built into the design: if the vault fills secrets into a browser the agent controls, the agent can read them back from the page. A toolbox where the *tools* do the login on the server, and the agent only ever gets tool results, can't leak that way. The secret never enters the agent's context or any page it can read.

### 2. When would it truly need an app that only exists on the user's phone?

Your reasoning holds: with its own computer, most "app" tasks have a website. The real wall isn't phone apps. It's **trust that's tied to the user's phone**:

- **Approvals on the user's device.** EU banks confirm card payments in the user's banking app (Strong Customer Authentication). Two-factor codes go to *your* number or authenticator, not Instinct's. ID Austria logins need the app on your phone. The agent's computer can't do any of these.
- **Physical presence:** unlocking a scooter, a shared car or a smart lock, all over Bluetooth, NFC or a QR scan on the spot.
- **Services that really are app-only**, or have app-only features. Some ride-hailing and scooter services, many banking actions, WhatsApp as a primary device.
- **Tickets and passes tied to a device:** a mobile ticket or wallet pass that has to sit on *your* phone.

So the gap your toolbox fills is less "operate phone apps" and more **standing in for the user's phone as the trust anchor**:
- **An approval relay:** the agent asks, and you approve with one tap.
- **An agent wallet:** the agent pays within its budget without triggering your bank's in-app approval every time.

Even the ÖBB demo can hit this: paying with your own card may need approval in your banking app.

**Sources for these answers:** [Transmit Security: who is really logging in?](https://transmitsecurity.com/blog/your-ai-assistant-has-the-keys-but-who-is-really-logging-in) · [Refractal: how (in)secure is Instinct](https://refractal-ai.com/blog/how-insecure-is-instinct-really) · [Fintech Brainfood: Instinct and commerce](https://www.fintechbrainfood.com/p/instinct-consumer-agent) · [PersonalAgentBench teardown](https://personalagentbench.com/agents/instinct/) · [Is Instinct safe?](https://personalagentbench.com/is-instinct-safe/) · [explainx: Instinct + 1Password (reads like promotion)](https://explainx.ai/blog/instinct-1password-ai-agent-account-vaults-2026) · [eesel: set it up safely](https://www.eesel.ai/blog/instinct-ai)



## Sources

- [TechCrunch: Instinct brings its AI agent to group chats](https://techcrunch.com/2026/10/05/instinct-brings-its-ai-agent-to-group-chats-even-for-friends-without-an-account/)
- [eesel: Instinct AI explained](https://www.eesel.ai/blog/instinct-ai) · [eesel: Instinct AI review 2026](https://www.eesel.ai/blog/instinct-ai-review)
- [squad.so: what it does, access, limits](https://squad.so/resources/instinct-ai) · [swytchcode: access and pricing](https://www.swytchcode.com/content/instinct-ai-guide)
- [hokai.io: pricing, limits, alternatives](https://hokai.io/hub/agents/instinct) · [alphamatch: review](https://www.alphamatch.ai/blog/instinct-ai-personal-assistant-review-2026)
- [permit.io: security and permissions](https://www.permit.io/blog/instinct-ai-agent-security-fleet-of-ai-agents)
- Grok Bot supports any MCP or API: [docs.grok.com/grok-bot/overview](https://docs.grok.com/grok-bot/overview)


