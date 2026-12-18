# Reed · How tools talk to a site

At capture time, someone *looks* at the site: a human, or an exploring agent with a model. At run time, **no model looks at anything.** A tool is plain code, and the main agent never sees a website.

| How the tool talks to the site | Works for | Speed | Breaks when |
|---|---|---|---|
| **1. Calls the site's hidden API** | most modern sites. Their own page code fetches data from the server as JSON, and the tool sends the same requests directly | fastest, milliseconds | the site changes those internal requests, or bot protection blocks them |
| **2. Sends the form and reads the HTML** | old, clunky, server-rendered sites. Often the *easiest* case | fast | the page layout changes |
| **3. A headless browser script** | sites that only work in a real browser (heavy JavaScript, protection checks) | a few seconds | the interface changes |

- **Headless** means a real browser running on the runner with no window, like a browser with the monitor unplugged. It loads the site and replays a fixed recorded script with new parameters. The site is open, but nobody watches it and no model makes decisions.
- **"No API" almost never means no way in.** Nearly every website has an internal API, because its own pages need one. It's just undocumented. That's why capture records the **network traffic**, not only the clicks.
- **Mixing is fine.** One toolset can use way 1 for searching and way 3 for checkout. The generator picks the cheapest way that works for each action.
- **Where a browser is used:** during capture (human or exploring agent), inside "way 3" tools at run time (headless, no model), and when a broken tool gets repaired. Never by the main agent.

**A two-minute check for a site:** open it in Chrome, open DevTools (`Cmd+Option+I`) → **Network** → filter **Fetch/XHR**, and run a search. If a request returns the results as JSON, it's a "way 1" site.
