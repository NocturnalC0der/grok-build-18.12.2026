// Asks the toolbox for tool calls, runs them in the open ÖBB tab, sends results back.
// Contract with the toolbox (Roland):
//   GET  {url}/tab/next    -> 204 (nothing) or {"id": "...", "tool": "search_connections", "args": {...}}
//   POST {url}/tab/result  <- {"id": "...", "ok": true, "result": {...}} or {"id": "...", "ok": false, "error": "..."}
//   Both send header "Authorization: Bearer {token}".
async function cfg() { return chrome.storage.local.get(["url", "tok"]); }

async function obbTab() {
  const tabs = await chrome.tabs.query({ url: "https://shop.oebbtickets.at/*" });
  return tabs[0];
}

async function poll() {
  const { url, tok } = await cfg();
  if (!url) return;
  const headers = { "Authorization": "Bearer " + (tok || ""), "Content-Type": "application/json" };
  let job;
  try {
    const r = await fetch(url + "/tab/next", { headers });
    if (r.status !== 200) return;
    job = await r.json();
  } catch (e) { return; }
  let reply;
  const tab = await obbTab();
  if (!tab) {
    reply = { id: job.id, ok: false, error: "No ÖBB tab is open. Open shop.oebbtickets.at in Chrome." };
  } else {
    try {
      const res = await chrome.tabs.sendMessage(tab.id, { tool: job.tool, args: job.args || {} });
      reply = { id: job.id, ...res };
    } catch (e) {
      reply = { id: job.id, ok: false, error: "ÖBB tab did not answer: " + e.message };
    }
  }
  await fetch(url + "/tab/result", { method: "POST", headers, body: JSON.stringify(reply) }).catch(() => {});
}

// Poll every 2 seconds while the browser is open.
setInterval(poll, 2000);
chrome.alarms.create("keepalive", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener(poll);
