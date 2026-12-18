// Runs inside the user's own ÖBB tab. Calls ÖBB's API the same way the page does.
const HDR = {
  "accept": "application/json, text/plain, */*",
  "content-type": "application/json",
  "channel": "inet", "clientid": "1", "lang": "en",
  "x-ts-travelevents": "disabled", "ts-settings-shoppingcart-new": "false",
};
let session = null;

async function api(method, path, body, params) {
  const u = new URL(path, location.origin);
  if (params) for (const [k, v] of Object.entries(params)) [].concat(v).forEach(x => u.searchParams.append(k, x));
  const r = await fetch(u, { method, headers: { ...HDR, ...(session || {}) }, body: body ? JSON.stringify(body) : undefined, credentials: "include" });
  const t = await r.text();
  if (!r.ok) throw new Error(`ÖBB ${path}: HTTP ${r.status} ${t.slice(0, 200)}`);
  return t ? JSON.parse(t) : {};
}

async function ensureSession() {
  if (session) return;
  session = {};
  const tok = await api("GET", "/api/domain/v1/anonymousToken");
  session.accesstoken = tok.access_token;
  const s = await api("POST", "/api/sessions/v1", {});
  session["x-ts-supportid"] = s.supportId || "";
  setTimeout(() => { session = null; }, Math.max(60, (tok.expires_in || 600) - 60) * 1000);
}

const passenger = () => [{
  me: false, remembered: false, markedForDeath: false,
  challengedFlags: { hasHandicappedPass: false, hasAssistanceDog: false, hasWheelchair: false, hasAttendant: false },
  cards: [], relations: [], id: Math.floor(1e9 + Math.random() * 1e9), type: "ADULT",
  birthdateChangeable: true, birthdateDeletable: true, nameChangeable: true, passengerDeletable: true,
}];

async function station(name) {
  const list = await api("GET", "/api/hafas/v1/stations", null, { name, count: 10 });
  const named = list.filter(x => x.name && x.number);
  if (!named.length) throw new Error("No station found for " + name);
  const s = named.find(x => x.name.toLowerCase() === name.toLowerCase()) || named[0];
  return { number: s.number, longitude: s.longitude, latitude: s.latitude, name: s.name, meta: s.meta || "" };
}

const tools = {
  // read: find trains with times and prices
  async search_connections({ from, to, datetime }) {
    await ensureSession();
    const f = await station(from), t = await station(to);
    const dt = datetime.length === 16 ? datetime + ":00.000" : datetime;
    const ta = await api("POST", "/api/offer/v2/travelActions", {
      departureTime: true, from: f, to: t, datetime: dt, customerVias: [],
      travelActionTypes: ["timetable"], filter: { productTypes: [], history: true, maxEntries: 5, channel: "inet" },
    });
    const pick = p => ({ latitude: p.latitude, longitude: p.longitude, name: p.name, number: p.number });
    const tt = await api("POST", "/api/hafas/v4/timetable", {
      travelActionId: ta.travelActions[0].id, datetimeDeparture: dt,
      filter: { regionaltrains: false, direct: false, wheelchair: false, bikes: false, trains: false, motorail: false, connections: [] },
      passengers: passenger(), entryPointId: "timetable", count: 5,
      debugFilter: { noAggregationFilter: false, noEqclassFilter: false, noNrtpathFilter: false, noPaymentFilter: false, useTripartFilter: false, noVbxFilter: false, noCategoriesFilter: false },
      sortType: "DEPARTURE", from: pick(f), to: pick(t),
    });
    const conns = tt.connections || [];
    const pr = conns.length ? await api("GET", "/api/offer/v1/prices", null, { "connectionIds[]": conns.map(c => c.id) }) : { offers: [] };
    const price = Object.fromEntries((pr.offers || []).map(o => [o.connectionId, o.price]));
    return conns.map(c => ({
      connection_id: c.id,
      departure: c.from.departure, arrival: c.to.arrival,
      from: c.from.name, to: c.to.name,
      trains: c.sections.filter(s => s.category).map(s => `${s.category.displayName} ${s.category.number}`).join(" / "),
      price_eur: price[c.id] ?? null,
    }));
  },

  // read: available fares for one connection
  async select_fare({ connection_id }) {
    await ensureSession();
    const o = await api("POST", "/api/offer/v6/offers", {
      selection: { connectionId: connection_id, offerSections: [] },
      ignoreSelectionOnOfferChange: false, passengers: passenger(),
    });
    return { connection_id, offer_sections: o.offerSections, offer_error: o.offerError };
  },

  // act: only after the user approved on the phone. Stops before payment.
  async prepare_checkout() {
    return { ok: false, stopped: true, note: "prepare_checkout needs the user's approval and passenger name; payment is never done by the agent." };
  },
};

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  const fn = tools[msg.tool];
  if (!fn) { sendResponse({ ok: false, error: "Unknown tool " + msg.tool }); return; }
  fn(msg.args).then(result => sendResponse({ ok: true, result }))
              .catch(e => sendResponse({ ok: false, error: String(e.message || e) }));
  return true;
});
