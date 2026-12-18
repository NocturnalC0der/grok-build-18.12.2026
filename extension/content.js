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

// passengers: {adults: 2, children_ages: [7]}. Default 1 adult.
// Children use type CHILD with a birth date from the age (not seen in the recording yet; ÖBB may reject it).
function passenger(spec) {
  const adults = Math.max(1, Math.min(9, Number((spec && spec.adults) || 1)));
  const kids = ((spec && spec.children_ages) || []).map(Number).filter(a => a >= 0 && a < 15);
  const base = type => ({
    me: false, remembered: false, markedForDeath: false,
    challengedFlags: { hasHandicappedPass: false, hasAssistanceDog: false, hasWheelchair: false, hasAttendant: false },
    cards: [], relations: [], id: Math.floor(1e9 + Math.random() * 1e9), type,
    birthdateChangeable: true, birthdateDeletable: true, nameChangeable: true, passengerDeletable: true,
  });
  const list = Array.from({ length: adults }, () => base("ADULT"));
  const today = new Date();
  for (const age of kids) {
    const b = new Date(today.getFullYear() - age - 1, today.getMonth(), today.getDate() + 1);
    list.push({ ...base("CHILD"), birthDate: b.toISOString().slice(0, 10) });
  }
  return list;
}

async function station(name) {
  const list = await api("GET", "/api/hafas/v1/stations", null, { name, count: 10 });
  const named = list.filter(x => x.name && x.number);
  if (!named.length) throw new Error("No station found for " + name);
  const s = named.find(x => x.name.toLowerCase() === name.toLowerCase()) || named[0];
  return { number: s.number, longitude: s.longitude, latitude: s.latitude, name: s.name, meta: s.meta || "" };
}

const tools = {
  // read: find trains with times and prices
  async search_connections({ from, to, datetime, passengers }) {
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
      passengers: passenger(passengers), entryPointId: "timetable", count: 5,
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
      passengers: passengers || { adults: 1 },
    }));
  },

  // read: available fares for one connection
  async select_fare({ connection_id, passengers }) {
    await ensureSession();
    const o = await api("POST", "/api/offer/v6/offers", {
      selection: { connectionId: connection_id, offerSections: [] },
      ignoreSelectionOnOfferChange: false, passengers: passenger(passengers),
    });
    return { connection_id, offer_sections: o.offerSections, offer_error: o.offerError };
  },

  // act: only after the user approved on the phone. Puts the ticket in the ÖBB cart. Never pays.
  async prepare_checkout({ connection_id, offer_id, first_name, last_name, passengers }) {
    await ensureSession();
    const pax = passenger(passengers);
    const o = await api("POST", "/api/offer/v6/offers", {
      selection: { connectionId: connection_id, offerSections: [] },
      ignoreSelectionOnOfferChange: false, passengers: pax,
    });
    const sec = (o.offerSections || [])[0];
    if (!sec) throw new Error("No offer for this train: " + JSON.stringify(o.offerError || {}).slice(0, 200));
    const tc = sec.travelClasses.find(c => c.isSelected) || sec.travelClasses[0];
    const offers = tc.offers || [];
    const offer = offers.find(x => x.id === offer_id) || offers.slice().sort((x, y) => x.price - y.price)[0];
    if (!offer) throw new Error("No fare found for this train.");
    const first = first_name || "Max", last = last_name || "Mustermann";
    const selection = { connectionId: connection_id, offerSections: [{ class: tc.class, id: sec.id, offerId: offer.id, options: [] }] };
    // ÖBB's field names for the name are not in our recording; try the usual spellings.
    const variants = [{ firstname: first, lastname: last }, { firstName: first, lastName: last }];
    let lastErr;
    for (const v of variants) {
      try {
        const cart = await api("POST", "/api/order/v5/shoppingCart", { selection, passengers: pax.map(p => ({ ...p, ...v })) });
        let count = null;
        try { count = (await api("GET", "/api/order/v1/shoppingCart/count")).count; } catch (e) {}
        return { ok: true, in_cart: true, cart_count: count, price_eur: offer.price, class: tc.class,
                 passenger_name: first + " " + last, note: "Ticket is in the ÖBB cart. Payment stays with the user.",
                 cart_id: cart.id || null };
      } catch (e) { lastErr = e; }
    }
    throw lastErr;
  },
};

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  const fn = tools[msg.tool];
  if (!fn) { sendResponse({ ok: false, error: "Unknown tool " + msg.tool }); return; }
  fn(msg.args).then(result => sendResponse({ ok: true, result }))
              .catch(e => sendResponse({ ok: false, error: String(e.message || e) }));
  return true;
});
