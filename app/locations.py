"""
Location directory for Talent Market Scout.

Single source of truth for city / region / country → Adzuna country code.

ADZUNA_COUNTRIES : set of valid two-letter codes accepted in the API URL path.
LOCATION_MAP     : lowercase place name → Adzuna country code.
                   Covers countries, common aliases, and ~200 major cities.

Usage
-----
    from app.locations import resolve_country

    code, city = resolve_country(where="Bangalore", country_hint="")
    # → ("in", "Bangalore")
"""

# ---------------------------------------------------------------------------
# Valid Adzuna country codes (used as the URL path segment)
# ---------------------------------------------------------------------------

ADZUNA_COUNTRIES = {
    "us", "gb", "au", "ca", "de", "fr", "in",
    "nz", "za", "br", "nl", "sg", "at", "be",
    "mx", "pl", "ru",
}

# ---------------------------------------------------------------------------
# Location map  —  lowercase name → two-letter Adzuna country code
# ---------------------------------------------------------------------------

LOCATION_MAP: dict[str, str] = {

    # ── Country names & aliases ──────────────────────────────────────────
    "united states":    "us", "usa":            "us", "america":       "us",
    "us":               "us",
    "united kingdom":   "gb", "uk":             "gb", "great britain": "gb",
    "britain":          "gb", "england":        "gb", "scotland":      "gb",
    "wales":            "gb", "northern ireland": "gb",
    "gb":               "gb",
    "australia":        "au", "au":             "au",
    "canada":           "ca", "ca":             "ca",
    "germany":          "de", "deutschland":    "de", "de":            "de",
    "france":           "fr", "fr":             "fr",
    "india":            "in", "bharat":         "in", "in":            "in",
    "new zealand":      "nz", "nz":             "nz",
    "south africa":     "za", "za":             "za",
    "brazil":           "br", "brasil":         "br", "br":            "br",
    "netherlands":      "nl", "holland":        "nl", "nl":            "nl",
    "singapore":        "sg", "sg":             "sg",
    "austria":          "at", "at":             "at",
    "belgium":          "be", "belgique":       "be", "be":            "be",
    "mexico":           "mx", "méxico":         "mx", "mx":            "mx",
    "poland":           "pl", "polska":         "pl", "pl":            "pl",
    "russia":           "ru", "ru":             "ru",

    # ── United States — cities ───────────────────────────────────────────
    "new york":         "us", "new york city":  "us", "nyc":           "us",
    "los angeles":      "us", "la":             "us",
    "chicago":          "us",
    "houston":          "us",
    "phoenix":          "us",
    "philadelphia":     "us",
    "san antonio":      "us",
    "san diego":        "us",
    "dallas":           "us",
    "austin":           "us",
    "san jose":         "us",
    "san francisco":    "us", "sf":             "us", "bay area":      "us",
    "seattle":          "us",
    "denver":           "us",
    "boston":           "us",
    "washington dc":    "us", "dc":             "us",
    "nashville":        "us",
    "miami":            "us",
    "atlanta":          "us",
    "minneapolis":      "us",
    "portland":         "us",
    "las vegas":        "us",
    "detroit":          "us",
    "memphis":          "us",
    "louisville":       "us",
    "baltimore":        "us",
    "raleigh":          "us",
    "charlotte":        "us",
    "pittsburgh":       "us",
    "salt lake city":   "us",
    "kansas city":      "us",
    "columbus":         "us",
    "indianapolis":     "us",

    # ── United Kingdom — cities ──────────────────────────────────────────
    "london":           "gb",
    "manchester":       "gb",
    "birmingham":       "gb",
    "leeds":            "gb",
    "glasgow":          "gb",
    "liverpool":        "gb",
    "bristol":          "gb",
    "sheffield":        "gb",
    "edinburgh":        "gb",
    "cardiff":          "gb",
    "belfast":          "gb",
    "nottingham":       "gb",
    "leicester":        "gb",
    "coventry":         "gb",
    "bradford":         "gb",
    "cambridge":        "gb",
    "oxford":           "gb",
    "reading":          "gb",
    "brighton":         "gb",
    "southampton":      "gb",

    # ── Australia — cities ───────────────────────────────────────────────
    "sydney":           "au",
    "melbourne":        "au",
    "brisbane":         "au",
    "perth":            "au",
    "adelaide":         "au",
    "gold coast":       "au",
    "canberra":         "au",
    "hobart":           "au",
    "darwin":           "au",

    # ── Canada — cities ──────────────────────────────────────────────────
    "toronto":          "ca",
    "vancouver":        "ca",
    "montreal":         "ca", "montréal":       "ca",
    "calgary":          "ca",
    "edmonton":         "ca",
    "ottawa":           "ca",
    "winnipeg":         "ca",
    "quebec city":      "ca", "québec":         "ca",
    "hamilton":         "ca",

    # ── Germany — cities ─────────────────────────────────────────────────
    "berlin":           "de",
    "munich":           "de", "münchen":        "de",
    "hamburg":          "de",
    "cologne":          "de", "köln":           "de",
    "frankfurt":        "de",
    "stuttgart":        "de",
    "düsseldorf":       "de", "dusseldorf":     "de",
    "dortmund":         "de",
    "essen":            "de",
    "leipzig":          "de",
    "dresden":          "de",
    "nuremberg":        "de", "nürnberg":       "de",

    # ── France — cities ──────────────────────────────────────────────────
    "paris":            "fr",
    "marseille":        "fr",
    "lyon":             "fr",
    "toulouse":         "fr",
    "nice":             "fr",
    "nantes":           "fr",
    "bordeaux":         "fr",
    "strasbourg":       "fr",
    "montpellier":      "fr",

    # ── India — cities & states ──────────────────────────────────────────
    "bangalore":        "in", "bengaluru":      "in",
    "mumbai":           "in", "bombay":         "in",
    "delhi":            "in", "new delhi":      "in",
    "hyderabad":        "in",
    "pune":             "in",
    "chennai":          "in", "madras":         "in",
    "kolkata":          "in", "calcutta":       "in",
    "ahmedabad":        "in",
    "surat":            "in",
    "jaipur":           "in",
    "lucknow":          "in",
    "kanpur":           "in",
    "nagpur":           "in",
    "indore":           "in",
    "bhopal":           "in",
    "patna":            "in",
    "ludhiana":         "in",
    "agra":             "in",
    "noida":            "in",
    "gurgaon":          "in", "gurugram":       "in",
    "chandigarh":       "in",
    "coimbatore":       "in",
    "kochi":            "in", "cochin":         "in",
    "visakhapatnam":    "in", "vizag":          "in",
    "bhubaneswar":      "in",
    "thiruvananthapuram": "in",
    # Indian states
    "karnataka":        "in",
    "maharashtra":      "in",
    "tamil nadu":       "in",
    "madhya pradesh":   "in",
    "uttar pradesh":    "in",
    "rajasthan":        "in",
    "gujarat":          "in",
    "haryana":          "in",
    "kerala":           "in",
    "west bengal":      "in",
    "telangana":        "in",
    "andhra pradesh":   "in",
    "punjab":           "in",

    # ── Netherlands — cities ─────────────────────────────────────────────
    "amsterdam":        "nl",
    "rotterdam":        "nl",
    "the hague":        "nl", "den haag":       "nl",
    "utrecht":          "nl",
    "eindhoven":        "nl",

    # ── Singapore ────────────────────────────────────────────────────────
    "singapore city":   "sg",

    # ── Brazil — cities ──────────────────────────────────────────────────
    "são paulo":        "br", "sao paulo":      "br",
    "rio de janeiro":   "br", "rio":            "br",
    "brasília":         "br", "brasilia":       "br",
    "belo horizonte":   "br",
    "curitiba":         "br",
    "porto alegre":     "br",

    # ── New Zealand — cities ─────────────────────────────────────────────
    "auckland":         "nz",
    "wellington":       "nz",
    "christchurch":     "nz",

    # ── South Africa — cities ────────────────────────────────────────────
    "johannesburg":     "za", "joburg":         "za",
    "cape town":        "za",
    "durban":           "za",
    "pretoria":         "za",

    # ── Mexico — cities ──────────────────────────────────────────────────
    "mexico city":      "mx", "ciudad de méxico": "mx",
    "guadalajara":      "mx",
    "monterrey":        "mx",

    # ── Poland — cities ──────────────────────────────────────────────────
    "warsaw":           "pl", "warszawa":       "pl",
    "krakow":           "pl", "kraków":         "pl",
    "wroclaw":          "pl", "wrocław":        "pl",
    "gdansk":           "pl", "gdańsk":         "pl",

    # ── Austria — cities ─────────────────────────────────────────────────
    "vienna":           "at", "wien":           "at",
    "graz":             "at",
    "linz":             "at",

    # ── Belgium — cities ─────────────────────────────────────────────────
    "brussels":         "be", "bruxelles":      "be",
    "antwerp":          "be", "antwerpen":      "be",
    "ghent":            "be", "gent":           "be",
}


# ---------------------------------------------------------------------------
# Public helper
# ---------------------------------------------------------------------------

def resolve_country(where: str, country_hint: str = "") -> tuple[str, str]:
    """
    Return (adzuna_country_code, city_param).

    adzuna_country_code : two-letter code for the Adzuna URL path
    city_param          : city/region string for the ?where= query param
                          (empty string = country-wide search)

    Priority
    --------
    1. country_hint is already a valid code  → use it, city = where
    2. country_hint matches LOCATION_MAP     → use that code, city = where
    3. Scan tokens of `where` in LOCATION_MAP from longest to shortest
    4. Remote / worldwide keywords           → "us", no city
    5. Fallback                              → "us", city = where
    """
    hint = (country_hint or "").strip().lower()
    loc  = (where or "").strip()
    loc_lower = loc.lower()

    # 1. Explicit valid code
    if hint in ADZUNA_COUNTRIES:
        city = loc if loc_lower != hint else ""
        return hint, city

    # 2. Hint is a country name/alias
    if hint in LOCATION_MAP:
        return LOCATION_MAP[hint], loc

    # 3. Scan `where` — try longest substrings first
    for name in sorted(LOCATION_MAP, key=len, reverse=True):
        if name in loc_lower:
            return LOCATION_MAP[name], loc

    # 4. Remote / worldwide
    if any(w in loc_lower for w in ("remote", "worldwide", "anywhere", "global", "wfh")):
        return "us", ""

    # 5. Fallback
    return "us", loc
