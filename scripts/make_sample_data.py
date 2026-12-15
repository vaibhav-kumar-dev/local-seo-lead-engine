"""Builds data/sample_places.json: made-up local businesses for the demo.

Every business, person, phone number and domain here is invented.
Domains use the reserved .example TLD and phone numbers use the 555-01xx range,
so nothing in this file points at a real company.
"""
import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "sample_places.json"

# name, trade, city, state, owner first name, timezone offset from UTC (winter)
BASE = [
    ("Kettle Creek Plumbing", "plumber", "Boise", "ID", "Dana", -7),
    ("Ridgeback Roofing Co.", "roofer", "Tulsa", "OK", "Marcus", -6),
    ("Northpaw HVAC", "hvac", "Omaha", "NE", "Priya", -6),
    ("Bright Arbor Dental", "dentist", "Raleigh", "NC", "Elena", -5),
    ("Copperline Electric", "electrician", "Spokane", "WA", "Tom", -8),
    ("Fernbrook Landscapes", "landscaper", "Knoxville", "TN", "Grace", -5),
    ("Gearhouse Auto Repair", "auto repair", "Fort Worth", "TX", "Luis", -6),
    ("Quietnest Pest Control", "pest control", "Columbus", "OH", "Aaron", -5),
    ("Bluewater Pipe & Drain", "plumber", "Tacoma", "WA", "Nina", -8),
    ("Summit Shingle Roofing", "roofer", "Colorado Springs", "CO", "Caleb", -7),
    ("Cinder & Frost Heating", "hvac", "Reno", "NV", "Rosa", -8),
    ("Maple Row Family Dentistry", "dentist", "Madison", "WI", "Owen", -6),
    ("Lantern Electric Services", "electrician", "Chattanooga", "TN", "Keisha", -5),
    ("Pinehollow Lawn & Garden", "landscaper", "Lexington", "KY", "Henry", -5),
    ("Torque Street Garage", "auto repair", "Mesa", "AZ", "Victor", -7),
    ("Fieldguard Pest Solutions", "pest control", "Greenville", "SC", "Monica", -5),
    ("Harborview Smiles", "dentist", "Portland", "ME", "Julia", -5),
    ("Oakridge Climate Pros", "hvac", "Little Rock", "AR", "Derek", -6),
]

CATEGORY = {
    "plumber": "Plumber",
    "roofer": "Roofing contractor",
    "hvac": "HVAC contractor",
    "dentist": "Dentist",
    "electrician": "Electrician",
    "landscaper": "Landscaper",
    "auto repair": "Auto repair shop",
    "pest control": "Pest control service",
}

WRONG_CATEGORY = {
    "plumber": "Contractor",
    "roofer": "Contractor",
    "hvac": "Air conditioning store",
    "dentist": "Medical clinic",
    "electrician": "Contractor",
    "landscaper": "Gardener",
    "auto repair": "Car dealer",
    "pest control": "Home services",
}

AREA = {"Boise": "208", "Tulsa": "918", "Omaha": "402", "Raleigh": "919", "Spokane": "509",
        "Knoxville": "865", "Fort Worth": "817", "Columbus": "614", "Tacoma": "253",
        "Colorado Springs": "719", "Reno": "775", "Madison": "608", "Chattanooga": "423",
        "Lexington": "859", "Mesa": "480", "Greenville": "864", "Portland": "207", "Little Rock": "501"}

COMPETITOR_WORDS = ["Apex", "Cityline", "Granite", "Liberty", "Keystone", "Redline", "Evergreen",
                    "Ironwood", "Beacon", "Trueline", "Crestview", "Fairway", "Silverleaf", "Prairie"]

# Hand-tuned profiles so the board shows a real spread of scores and outcomes.
# missing: checks this business fails. email: verification result from the
# client's existing email-check workflow.
PROFILES = {
    "Kettle Creek Plumbing": dict(missing={"replies", "posts", "schema", "title", "speed"}, reviews=23, email="verified"),
    "Ridgeback Roofing Co.": dict(missing={"photos", "replies", "posts", "meta", "schema", "call"}, reviews=41, email="verified"),
    "Northpaw HVAC": dict(missing={"posts", "schema"}, reviews=212, email="verified"),
    "Bright Arbor Dental": dict(missing={"category", "replies", "nap", "speed", "description"}, reviews=132, email="verified"),
    "Copperline Electric": dict(missing={"hours", "photos", "replies", "posts", "ssl", "title", "schema", "call", "h1"}, reviews=9, email="verified"),
    "Fernbrook Landscapes": dict(missing={"posts", "services", "schema", "speed"}, reviews=120, email="risky"),
    "Gearhouse Auto Repair": dict(missing={"replies", "nap", "schema", "title"}, reviews=118, email="verified"),
    "Quietnest Pest Control": dict(missing={"photos", "posts", "description", "meta", "schema"}, reviews=31, email="verified"),
    "Bluewater Pipe & Drain": dict(missing={"replies", "posts", "speed"}, reviews=96, email="verified", history="sent"),
    "Summit Shingle Roofing": dict(missing={"category", "photos", "replies", "posts", "title", "schema"}, reviews=18, email="verified", history="replied"),
    "Cinder & Frost Heating": dict(missing={"posts", "meta"}, reviews=301, email="verified", history="client"),
    "Maple Row Family Dentistry": dict(missing={"replies", "schema", "speed", "posts"}, reviews=146, email="verified", history="client"),
    "Lantern Electric Services": dict(missing={"replies", "posts", "schema", "nap", "title"}, reviews=27, email="invalid"),
    "Pinehollow Lawn & Garden": dict(missing={"hours", "posts", "services", "schema", "call"}, reviews=14, email="verified", opted_out=True),
    "Torque Street Garage": dict(missing={"replies", "posts", "speed", "schema", "meta"}, reviews=151, email="verified"),
    "Fieldguard Pest Solutions": dict(missing={"posts"}, reviews=143, email="verified"),
    "Harborview Smiles": dict(missing={"replies", "posts", "schema", "description", "speed"}, reviews=129, email="verified", history="sent"),
    "Oakridge Climate Pros": dict(missing={"photos", "replies", "posts", "schema", "title", "call"}, reviews=12, email="verified", history="replied_no"),
}


def slug(name: str) -> str:
    keep = "".join(ch.lower() if ch.isalnum() else "-" for ch in name.replace("&", "and"))
    return "-".join(part for part in keep.split("-") if part)


def build() -> list[dict]:
    places = []
    for i, (name, trade, city, state, first, tz) in enumerate(BASE, start=1):
        rnd = random.Random(i * 7919)
        prof = PROFILES[name]
        miss = prof["missing"]
        domain = slug(name).replace("-", "") + ".example"
        comp_reviews = [rnd.randint(90, 260) for _ in range(3)]
        competitors = [
            {
                "name": f"{rnd.choice(COMPETITOR_WORDS)} {CATEGORY[trade].split()[0]} {suffix}",
                "rating": round(rnd.uniform(4.5, 4.9), 1),
                "reviews": comp_reviews[j],
            }
            for j, suffix in enumerate(["Pros", "Co.", "Group"])
        ]
        trade_word = trade if trade not in ("hvac",) else "HVAC"
        place = {
            "id": f"p{i:02d}",
            "name": name,
            "trade": trade,
            "city": city,
            "state": state,
            "tz_offset": tz,
            "phone": f"({AREA.get(city, '208')}) 555-01{i:02d}",
            "website": f"https://{domain}",
            "gbp": {
                "primary_category": WRONG_CATEGORY[trade] if "category" in miss else CATEGORY[trade],
                "hours_set": "hours" not in miss,
                "photos": rnd.randint(2, 8) if "photos" in miss else rnd.randint(14, 60),
                "reviews": prof["reviews"],
                "rating": round(rnd.uniform(3.9, 4.2), 1) if prof["reviews"] < 20 else round(rnd.uniform(4.4, 4.9), 1),
                "review_response_rate": round(rnd.uniform(0.0, 0.25), 2) if "replies" in miss else round(rnd.uniform(0.6, 0.95), 2),
                "last_post_days": None if "posts" in miss and rnd.random() < 0.6 else (rnd.randint(70, 240) if "posts" in miss else rnd.randint(2, 20)),
                "description": "description" not in miss,
                "services_listed": "services" not in miss,
            },
            "site": {
                "ssl": "ssl" not in miss,
                "title": (f"Home | {name}" if "title" in miss else f"{trade_word.title() if trade != 'hvac' else 'HVAC'} in {city}, {state} | {name}"),
                "meta_description": None if "meta" in miss else f"{name} serves {city} and nearby areas. Call for same-week service.",
                "h1": None if "h1" in miss else f"{city}'s trusted {trade_word}",
                "localbusiness_schema": "schema" not in miss,
                "nap_matches_gbp": "nap" not in miss,
                "mobile_lcp_s": round(rnd.uniform(3.4, 6.8), 1) if "speed" in miss else round(rnd.uniform(1.4, 2.4), 1),
                "click_to_call": "call" not in miss,
            },
            "competitors": competitors,
            "owner": {
                "first_name": first,
                "email": f"{first.lower()}@{domain}",
                "email_status": prof["email"],
            },
            "is_chain": False,
            "opted_out": bool(prof.get("opted_out")),
            "history": prof.get("history"),
        }
        places.append(place)

    # Two records the pipeline should drop: a duplicate listing and a franchise.
    dup = json.loads(json.dumps(places[0]))
    dup["id"] = "p90"
    dup["name"] = "Kettle Creek Plumbing LLC"
    places.append(dup)
    places.append({
        **json.loads(json.dumps(places[6])),
        "id": "p91",
        "name": "SpeedyFix Auto #214",
        "website": "https://speedyfixauto.example/locations/214",
        "phone": "(208) 555-0191",
        "is_chain": True,
        "owner": {"first_name": None, "email": None, "email_status": None},
        "history": None,
    })
    return places


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(build(), indent=2))
    print(f"wrote {OUT}")
