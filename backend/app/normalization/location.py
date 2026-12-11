"""Parse free-text locations into city / region / ISO country code.

Only facts present in the text are extracted. If a country cannot be identified it stays None.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.normalization.text import fold

_COUNTRIES: dict[str, str] = {
    "deutschland": "DE",
    "germany": "DE",
    "de": "DE",
    "deu": "DE",
    "osterreich": "AT",
    "austria": "AT",
    "at": "AT",
    "schweiz": "CH",
    "switzerland": "CH",
    "suisse": "CH",
    "ch": "CH",
    "netherlands": "NL",
    "niederlande": "NL",
    "nederland": "NL",
    "france": "FR",
    "frankreich": "FR",
    "spain": "ES",
    "spanien": "ES",
    "espana": "ES",
    "portugal": "PT",
    "italy": "IT",
    "italien": "IT",
    "poland": "PL",
    "polen": "PL",
    "ireland": "IE",
    "irland": "IE",
    "united kingdom": "GB",
    "uk": "GB",
    "england": "GB",
    "great britain": "GB",
    "united states": "US",
    "usa": "US",
    "us": "US",
    "canada": "CA",
    "india": "IN",
    "belgium": "BE",
    "belgien": "BE",
    "denmark": "DK",
    "danemark": "DK",
    "sweden": "SE",
    "schweden": "SE",
    "czech republic": "CZ",
    "czechia": "CZ",
    "lithuania": "LT",
    "estonia": "EE",
    "romania": "RO",
    "bulgaria": "BG",
    "greece": "GR",
    "luxembourg": "LU",
    "norway": "NO",
    "finland": "FI",
    "israel": "IL",
    "singapore": "SG",
    "australia": "AU",
    "brazil": "BR",
    "mexico": "MX",
    "japan": "JP",
}

# Canonical city names (German spelling) for common German cities, keyed by folded aliases.
_GERMAN_CITIES: dict[str, str] = {
    "munich": "München",
    "munchen": "München",
    "muenchen": "München",
    "nuremberg": "Nürnberg",
    "nurnberg": "Nürnberg",
    "nuernberg": "Nürnberg",
    "cologne": "Köln",
    "koln": "Köln",
    "koeln": "Köln",
    "ingolstadt": "Ingolstadt",
    "augsburg": "Augsburg",
    "regensburg": "Regensburg",
    "erlangen": "Erlangen",
    "furth": "Fürth",
    "wurzburg": "Würzburg",
    "bamberg": "Bamberg",
    "pfaffenhofen": "Pfaffenhofen",
    "landshut": "Landshut",
    "passau": "Passau",
    "berlin": "Berlin",
    "hamburg": "Hamburg",
    "frankfurt": "Frankfurt am Main",
    "frankfurt am main": "Frankfurt am Main",
    "stuttgart": "Stuttgart",
    "dusseldorf": "Düsseldorf",
    "duesseldorf": "Düsseldorf",
    "leipzig": "Leipzig",
    "dresden": "Dresden",
    "hannover": "Hannover",
    "hanover": "Hannover",
    "bremen": "Bremen",
    "essen": "Essen",
    "dortmund": "Dortmund",
    "bonn": "Bonn",
    "karlsruhe": "Karlsruhe",
    "mannheim": "Mannheim",
    "heidelberg": "Heidelberg",
    "aachen": "Aachen",
    "munster": "Münster",
    "freiburg": "Freiburg",
    "ulm": "Ulm",
    "darmstadt": "Darmstadt",
    "wiesbaden": "Wiesbaden",
    "mainz": "Mainz",
    "potsdam": "Potsdam",
    "kiel": "Kiel",
    "lubeck": "Lübeck",
    "bochum": "Bochum",
    "wuppertal": "Wuppertal",
    "bielefeld": "Bielefeld",
    "braunschweig": "Braunschweig",
    "kassel": "Kassel",
    "jena": "Jena",
    "rostock": "Rostock",
    "saarbrucken": "Saarbrücken",
    "wolfsburg": "Wolfsburg",
    "garching": "Garching",
    "unterschleissheim": "Unterschleißheim",
    "ottobrunn": "Ottobrunn",
    "herzogenaurach": "Herzogenaurach",
}

# German states, used to recognise "City, State" without a country.
_GERMAN_STATES = {
    "bayern",
    "bavaria",
    "baden-wurttemberg",
    "berlin",
    "brandenburg",
    "bremen",
    "hamburg",
    "hessen",
    "hesse",
    "mecklenburg-vorpommern",
    "niedersachsen",
    "lower saxony",
    "nordrhein-westfalen",
    "north rhine-westphalia",
    "nrw",
    "rheinland-pfalz",
    "rhineland-palatinate",
    "saarland",
    "sachsen",
    "saxony",
    "sachsen-anhalt",
    "saxony-anhalt",
    "schleswig-holstein",
    "thuringen",
    "thuringia",
}

_REMOTE_WORDS = re.compile(r"\b(remote|home ?office|homeoffice|anywhere|mobiles arbeiten)\b", re.I)


@dataclass(frozen=True)
class ParsedLocation:
    city: str | None
    region: str | None
    country: str | None
    mentions_remote: bool


def canonical_city(name: str) -> str:
    """Map an alias like 'Munich' to the stored canonical form 'München'."""
    folded = fold(name)
    return _GERMAN_CITIES.get(folded, name.strip())


def city_aliases(name: str) -> list[str]:
    """All spellings that map to the same canonical city (used for filtering)."""
    canonical = canonical_city(name)
    aliases = {canonical}
    for alias, target in _GERMAN_CITIES.items():
        if target == canonical:
            aliases.add(alias)
    return sorted(aliases)


def parse_location(raw: str | None) -> ParsedLocation:
    if not raw or not raw.strip():
        return ParsedLocation(None, None, None, False)

    mentions_remote = bool(_REMOTE_WORDS.search(raw))
    cleaned = re.sub(r"\(.*?\)", " ", raw)
    cleaned = _REMOTE_WORDS.sub(" ", cleaned)
    # Greenhouse often lists several locations: "Munich; Berlin" or "Munich, Germany | Remote".
    first = next((chunk for chunk in re.split(r"[;|/]| or | oder ", cleaned) if chunk.strip(" -–,")), "")
    first = re.sub(r"\s+[-–]\s+", ",", first)  # "Remote - Germany", "Berlin – Germany"
    parts = [p.strip(" -–") for p in first.split(",") if p.strip(" -–")]

    country: str | None = None
    region: str | None = None
    city: str | None = None

    remaining: list[str] = []
    for part in parts:
        folded = fold(part)
        if country is None and folded in _COUNTRIES:
            country = _COUNTRIES[folded]
        else:
            remaining.append(part)

    for part in remaining:
        folded = fold(part)
        if region is None and folded in _GERMAN_STATES and (city is not None or len(remaining) > 1):
            region = part
            country = country or "DE"
            continue
        if city is None:
            if re.fullmatch(r"\d{4,5}", folded):
                continue  # postcode only
            candidate = re.sub(r"^\d{4,5}\s+", "", part)  # "85049 Ingolstadt"
            if fold(candidate) in _GERMAN_STATES:
                region = region or candidate
                country = country or "DE"
                continue
            city = canonical_city(candidate)
            if fold(candidate) in _GERMAN_CITIES:
                country = country or "DE"
        elif region is None:
            region = part

    if country is None and mentions_remote and re.search(r"germany|deutschland", fold(raw)):
        country = "DE"

    return ParsedLocation(city=city, region=region, country=country, mentions_remote=mentions_remote)
