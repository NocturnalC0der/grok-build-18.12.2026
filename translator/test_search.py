"""Test: can we search ÖBB trains with plain HTTP (no browser)?

Run:  pip install requests
      python test_search.py

If it prints trains, the ÖBB toolset can use `http` tools.
If it prints a 403 or a Cloudflare page, we need `browser` tools (Playwright).
Never prints tokens.
"""
import random
import sys

import requests

BASE = "https://shop.oebbtickets.at"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36")

s = requests.Session()
s.headers.update({
    "accept": "application/json, text/plain, */*",
    "content-type": "application/json",
    "channel": "inet",
    "clientid": "1",
    "clientversion": "2.4.12524-TSPNEU-161486-2",
    "lang": "en",
    "origin": BASE,
    "referer": BASE + "/",
    "user-agent": UA,
    "x-ts-travelevents": "disabled",
    "ts-settings-shoppingcart-new": "false",
})


def check(r, step):
    if r.status_code >= 400 or "json" not in r.headers.get("content-type", ""):
        print(f"FAILED at {step}: HTTP {r.status_code}, {r.headers.get('content-type')}")
        print(r.text[:300])
        if r.status_code in (403, 503) or "cloudflare" in r.text.lower():
            print("=> Looks like Cloudflare blocked us. Use browser tools (Playwright).")
        sys.exit(1)
    return r.json()


def start_session():
    tok = check(s.get(BASE + "/api/domain/v1/anonymousToken"), "anonymousToken")
    s.headers["accesstoken"] = tok["access_token"]
    sess = check(s.post(BASE + "/api/sessions/v1", json={}), "sessions")
    s.headers["x-ts-supportid"] = sess.get("supportId", "")


def find_station(name):
    stations = check(s.get(BASE + "/api/hafas/v1/stations",
                           params={"name": name, "count": 10}), "stations")
    st = stations[0]
    return {k: st[k] for k in ("number", "longitude", "latitude", "name")} | {"meta": st.get("meta", "")}


def search_connections(origin, destination, datetime):
    start_session()
    frm, to = find_station(origin), find_station(destination)

    ta = check(s.post(BASE + "/api/offer/v2/travelActions", json={
        "departureTime": True, "from": frm, "to": to, "datetime": datetime + ":00.000",
        "customerVias": [], "travelActionTypes": ["timetable"],
        "filter": {"productTypes": [], "history": True, "maxEntries": 5, "channel": "inet"},
    }), "travelActions")
    action_id = ta["travelActions"][0]["id"]

    tt = check(s.post(BASE + "/api/hafas/v4/timetable", json={
        "travelActionId": action_id,
        "datetimeDeparture": datetime + ":00.000",
        "filter": {"regionaltrains": False, "direct": False, "wheelchair": False,
                   "bikes": False, "trains": False, "motorail": False, "connections": []},
        "passengers": [{"me": False, "remembered": False, "markedForDeath": False,
                        "challengedFlags": {"hasHandicappedPass": False, "hasAssistanceDog": False,
                                            "hasWheelchair": False, "hasAttendant": False},
                        "cards": [], "relations": [], "id": random.randint(10**9, 2 * 10**9),
                        "type": "ADULT", "birthdateChangeable": True, "birthdateDeletable": True,
                        "nameChangeable": True, "passengerDeletable": True}],
        "entryPointId": "timetable", "count": 5,
        "debugFilter": {"noAggregationFilter": False, "noEqclassFilter": False,
                        "noNrtpathFilter": False, "noPaymentFilter": False,
                        "useTripartFilter": False, "noVbxFilter": False, "noCategoriesFilter": False},
        "sortType": "DEPARTURE",
        "from": {k: frm[k] for k in ("latitude", "longitude", "name", "number")},
        "to": {k: to[k] for k in ("latitude", "longitude", "name", "number")},
    }), "timetable")
    conns = tt["connections"]

    prices = check(s.get(BASE + "/api/offer/v1/prices",
                         params={"connectionIds[]": [c["id"] for c in conns]}), "prices")
    price_by_id = {o["connectionId"]: o.get("price") for o in prices.get("offers", [])}

    return [{
        "connection_id": c["id"],
        "departure": c["from"]["departure"][11:16],
        "arrival": c["to"]["arrival"][11:16],
        "train": " / ".join(sec["category"]["displayName"] + " " + sec["category"]["number"]
                            for sec in c["sections"] if sec.get("category")),
        "price_eur": price_by_id.get(c["id"]),
    } for c in conns]


if __name__ == "__main__":
    trains = search_connections("Wien Hbf", "Salzburg Hbf", "2026-12-19T09:00")
    print("SUCCESS: plain HTTP works. First trains:")
    for t in trains[:3]:
        print(f'  {t["departure"]} -> {t["arrival"]}  {t["train"]}  €{t["price_eur"]}')
