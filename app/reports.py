"""Monthly client report numbers (made up for the demo).

In production these come from the Google Business Profile Performance API and
Search Console; the shape below is what the report template expects.
"""
from __future__ import annotations

MONTHS = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

SERIES = {
    "p11": {
        "calls": [41, 46, 52, 61, 70, 77],
        "directions": [88, 90, 97, 109, 118, 131],
        "site_clicks": [120, 133, 151, 166, 190, 204],
        "map_pack": {"furnace repair reno": [9, 7, 5, 4, 3, 2], "hvac company reno": [12, 10, 8, 6, 5, 4]},
        "done": ["Replied to 38 reviews", "Posted 4 offers", "Fixed the meta description", "Added 22 job photos"],
    },
    "p12": {
        "calls": [33, 35, 39, 44, 47, 55],
        "directions": [61, 64, 70, 76, 81, 90],
        "site_clicks": [95, 101, 118, 127, 139, 150],
        "map_pack": {"family dentist madison": [8, 8, 6, 5, 4, 3], "emergency dentist madison": [14, 11, 9, 7, 6, 6]},
        "done": ["Added LocalBusiness schema", "Cut mobile load time from 4.2 s to 2.1 s", "Replied to 29 reviews", "Posted 4 updates"],
    },
}


def client_reports(prospects: list[dict]) -> list[dict]:
    by_id = {p["id"]: p for p in prospects}
    out = []
    for pid, s in SERIES.items():
        p = by_id.get(pid)
        if not p:
            continue
        calls = s["calls"]
        change = round((calls[-1] - calls[-2]) / calls[-2] * 100)
        out.append({
            "id": pid,
            "name": p["name"],
            "city": p["city"],
            "state": p["state"],
            "trade": p["trade"],
            "billing": p.get("billing"),
            "months": MONTHS,
            "calls": calls,
            "directions": s["directions"],
            "site_clicks": s["site_clicks"],
            "map_pack": s["map_pack"],
            "done": s["done"],
            "headline": f"Calls from Google up {change}% on last month",
        })
    return out
