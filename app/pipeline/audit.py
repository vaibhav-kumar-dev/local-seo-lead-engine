"""Google Business Profile and website audit.

Every finding carries the exact value it was based on (``evidence``), so the
outreach writer can only quote facts the audit actually saw.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from statistics import mean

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

# Words a page title must contain (any of them) to count as "names the trade".
TRADE_WORDS = {
    "plumber": ("plumb",),
    "roofer": ("roof",),
    "hvac": ("hvac", "heating", "cooling", "air"),
    "dentist": ("dent",),
    "electrician": ("electric",),
    "landscaper": ("landscap", "lawn"),
    "auto repair": ("auto", "repair", "mechanic"),
    "pest control": ("pest",),
}


@dataclass(frozen=True)
class Finding:
    key: str
    area: str          # "gbp" or "site"
    label: str
    passed: bool
    weight: int
    evidence: str
    fix: str

    def as_dict(self) -> dict:
        return asdict(self)


def audit(place: dict) -> list[Finding]:
    """Run every check for one business. Weights add up to 100."""
    g, s = place["gbp"], place["site"]
    trade, city = place["trade"], place["city"]
    leaders = place.get("competitors") or []
    leader_avg = round(mean(c["reviews"] for c in leaders)) if leaders else None
    out: list[Finding] = []

    def add(key, area, label, passed, weight, evidence, fix):
        out.append(Finding(key, area, label, bool(passed), weight, evidence, fix))

    want = CATEGORY[trade]
    add("gbp_category", "gbp", "Primary category matches the trade",
        g["primary_category"] == want, 5,
        f'Primary category is "{g["primary_category"]}"',
        f'Set the primary category to "{want}"')
    add("gbp_hours", "gbp", "Opening hours are set", g["hours_set"], 5,
        "Opening hours are set" if g["hours_set"] else "No opening hours on the profile",
        "Add opening hours, including holiday hours")
    add("gbp_photos", "gbp", "At least 10 real photos", g["photos"] >= 10, 5,
        f'{g["photos"]} photos on the profile',
        "Add photos of the team, vans and finished jobs")
    if leader_avg:
        ok = g["reviews"] >= 0.6 * leader_avg
        add("gbp_reviews", "gbp", "Review count close to the map-pack leaders", ok, 10,
            f'{g["reviews"]} reviews, while the top 3 nearby average {leader_avg}',
            "Ask every finished job for a review with a short link")
    add("gbp_rating", "gbp", "Rating of 4.3 or higher", g["rating"] >= 4.3, 5,
        f'Rating is {g["rating"]}', "Reply to low reviews and fix the cause")
    pct = round(g["review_response_rate"] * 100)
    add("gbp_replies", "gbp", "Owner replies to most reviews", g["review_response_rate"] >= 0.5, 8,
        f"The owner replied to {pct}% of reviews",
        "Reply to every review within 2 days")
    days = g["last_post_days"]
    add("gbp_posts", "gbp", "Google post in the last 30 days", days is not None and days <= 30, 5,
        "No Google posts yet" if days is None else f"Last Google post was {days} days ago",
        "Post one offer or job photo every week")
    add("gbp_description", "gbp", "Business description filled in", g["description"], 4,
        "Description is filled in" if g["description"] else "Business description is empty",
        "Write a 600-character description with services and areas")
    add("gbp_services", "gbp", "Services listed", g["services_listed"], 3,
        "Services are listed" if g["services_listed"] else "No services listed on the profile",
        "List every service with a short description")

    title = s["title"] or ""
    names_trade = any(w in title.lower() for w in TRADE_WORDS[trade])
    add("site_ssl", "site", "Site loads over HTTPS", s["ssl"], 6,
        "HTTPS works" if s["ssl"] else "The site loads without HTTPS",
        "Install an SSL certificate and redirect HTTP to HTTPS")
    add("site_title", "site", "Home page title names the trade and city",
        names_trade and city.lower() in title.lower(), 8,
        f'Home page title is "{title}"',
        f'Use a title like "{want} in {city}, {place["state"]} | {place["name"]}"')
    add("site_meta", "site", "Meta description present", bool(s["meta_description"]), 5,
        "Meta description is set" if s["meta_description"] else "Home page has no meta description",
        "Write a 150-character description with the city and a call to action")
    add("site_h1", "site", "Main heading (H1) present", bool(s["h1"]), 4,
        f'H1 is "{s["h1"]}"' if s["h1"] else "Home page has no H1 heading",
        "Add one H1 that names the service and the city")
    add("site_schema", "site", "LocalBusiness schema", s["localbusiness_schema"], 8,
        "LocalBusiness schema found" if s["localbusiness_schema"] else "No LocalBusiness schema on the home page",
        "Add LocalBusiness JSON-LD with name, address, phone and hours")
    add("site_nap", "site", "Name, address and phone match Google", s["nap_matches_gbp"], 8,
        "Name, address and phone match the Google profile" if s["nap_matches_gbp"]
        else "The phone number on the site differs from the Google profile",
        "Use the same name, address and phone everywhere")
    lcp = s["mobile_lcp_s"]
    add("site_speed", "site", "Mobile page loads in 2.5 s or less", lcp <= 2.5, 6,
        f"Main content takes {lcp} s to load on mobile",
        "Compress images and defer scripts that block the page")
    add("site_call", "site", "Tap-to-call button on mobile", s["click_to_call"], 5,
        "Tap-to-call works" if s["click_to_call"] else "No tap-to-call button on mobile",
        "Add a sticky tap-to-call button for mobile visitors")
    return out


def summary(findings: list[Finding]) -> dict:
    """Score helpers used by the API and the dashboard."""
    health = sum(f.weight for f in findings if f.passed)
    gbp = sum(f.weight for f in findings if f.passed and f.area == "gbp")
    site = sum(f.weight for f in findings if f.passed and f.area == "site")
    return {"health": health, "gbp": gbp, "site": site, "opportunity": 100 - health}
