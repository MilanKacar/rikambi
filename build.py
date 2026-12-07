#!/usr/bin/env python3
"""
Static site generator for Auto dijelovi RIKAMBI.

Reads every listing from data/<id>/data.json and produces:

    dio/<slug>/index.html          one page per listing
    kategorija/<catslug>/index.html one page per category
    katalog/index.html             full catalog (paginated)
    uslovi-koriscenja/index.html   terms of use
    sitemap.xml                    regenerated index of all pages

Images are copied from data/<id>/*.{jpg,jpeg,png,webp} to
src/img/l/<id>/ so they can be replaced with watermarked versions later.

Run from the repository root:

    python3 build.py
"""

import json
import glob
import html
import math
import os
import re
import shutil

# --------------------------------------------------------------------------
# Site-wide configuration
# --------------------------------------------------------------------------

BASE_URL = "https://autodijelovi-rikambi.com"
SITE_NAME = "Auto dijelovi RIKAMBI"
GTM_ID = "GTM-5DJ3Z3GR"
PHONE_DISPLAY = "+387 65 030 222"
PHONE_TEL = "+38765030222"
EMAIL = "rikambi.bn@gmail.com"
ADDRESS = "Srpske dobrovoljačke garde 18, 76300 Bijeljina"
CITY = "Bijeljina"
INSTAGRAM = "https://www.instagram.com/rikambi_bn"
OLX = "https://rikambi_bn.olx.ba"

CATALOG_PER_PAGE = 48
PRICE_SUFFIX = " KM"

ROOT = os.path.dirname(os.path.abspath(__file__))
# Raw listings (data.json + original images) — MUST stay private, never published.
# Put the downloaded OLX export here. This folder is git-ignored.
DATA_DIR = os.path.join(ROOT, "_raw")
# Watermarked / edited images (same <id>/<nn>.jpg layout). Optional; falls back to _raw.
EDITED_IMG_DIR = os.path.join(ROOT, "_raw_edited")
# Where published (served) images are written.
SITE_IMG_DIR = os.path.join(ROOT, "src", "img", "l")

# Shared visual language with the existing index.html landing page.
BRAND_BLUE = "#0483c6"
FONT_LINK = (
    '<link href="https://fonts.googleapis.com" rel="preconnect" />'
    '<link crossorigin="" href="https://fonts.gstatic.com" rel="preconnect" />'
    '<link href="https://fonts.googleapis.com/css2?family=Roboto:ital,wght@0,100..900;1,100..900&display=swap" rel="stylesheet" />'
)

KNOWN_BRANDS = [
    "Volkswagen", "VW", "Audi", "Škoda", "Skoda", "Seat", "Opel", "Renault",
    "Dacia", "Peugeot", "Pezo", "Citroën", "Citroen", "Ford", "Fiat",
    "Alfa Romeo", "Lancia", "Mercedes", "Mercedes-Benz", "BMW", "Toyota",
    "Honda", "Nissan", "Mazda", "Hyundai", "Kia", "Suzuki", "Volvo", "Mini",
]

# brand -> canonical slug + display name
BRAND_SLUGS = {
    "Volkswagen": ("volkswagen", "Volkswagen"),
    "Audi": ("audi", "Audi"),
    "Škoda": ("skoda", "Škoda"),
    "Seat": ("seat", "Seat"),
    "Opel": ("opel", "Opel"),
    "Renault": ("renault", "Renault"),
    "Dacia": ("dacia", "Dacia"),
    "Peugeot": ("peugeot", "Peugeot"),
    "Citroën": ("citroen", "Citroën"),
    "Ford": ("ford", "Ford"),
    "Fiat": ("fiat", "Fiat"),
    "Alfa Romeo": ("alfa-romeo", "Alfa Romeo"),
    "Lancia": ("lancia", "Lancia"),
    "Mercedes-Benz": ("mercedes-benz", "Mercedes-Benz"),
    "BMW": ("bmw", "BMW"),
    "Toyota": ("toyota", "Toyota"),
    "Honda": ("honda", "Honda"),
    "Nissan": ("nissan", "Nissan"),
    "Mazda": ("mazda", "Mazda"),
    "Hyundai": ("hyundai", "Hyundai"),
    "Kia": ("kia", "Kia"),
    "Suzuki": ("suzuki", "Suzuki"),
    "Volvo": ("volvo", "Volvo"),
    "Mini": ("mini", "Mini"),
}

# Car models / codenames that imply a manufacturer when no explicit brand word appears.
MODEL_TO_BRAND = {
    "Volkswagen": [
        "Golf", "Passat", "Pasat", "Polo", "Jetta", "Jeta", "Bora", "Caddy",
        "Cady", "Touran", "Turan", "Tiguan", "TIguan", "Sharan", "Arteon",
        "Up!", "Lupo", "Scirocco", "Amarok", "Transporter", "Multivan",
        "Beetle", "Eos", "Phaeton", "T-Roc", "T-Cross", "ID.3", "ID.4",
    ],
    "Audi": [
        "A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "Q2", "Q3", "Q5",
        "Q7", "Q8", "TT", "R8",
    ],
    "Škoda": [
        "Octavia", "Oktavija", "Fabia", "Fabija", "Superb", "Kodiaq", "Karoq",
        "Rapid", "Yeti", "Citigo", "Scala", "Kamiq", "Roomster",
    ],
    "Seat": ["Ibiza", "Leon", "Toledo", "Altea", "Alhambra", "Ateca", "Arona", "Tarraco", "Cordoba"],
    "Opel": [
        "Astra", "Corsa", "Vectra", "Insignia", "Zafira", "Meriva", "Mokka",
        "Antara", "Omega", "Combo", "Vivaro", "Grandland", "Crossland", "Adam",
    ],
    "Renault": [
        "Clio", "Megane", "Laguna", "Scenic", "Captur", "Kadjar", "Kangoo",
        "Trafic", "Master", "Twingo", "Modus", "Fluence", "Duster", "Zoe",
        "Talisman", "Espace", "Koleos", "Thalia", "Symbol",
    ],
    "Dacia": ["Sandero", "Logan", "Duster", "Lodgy", "Dokker", "Spring", "Jogger"],
    "Peugeot": [
        "206", "207", "208", "306", "307", "308", "406", "407", "508", "2008",
        "3008", "5008", "Partner", "Expert", "Boxer", "Rifter", "Bipper",
    ],
    "Citroën": [
        "C1", "C2", "C3", "C4", "C5", "C6", "C8", "Berlingo", "Xsara",
        "Saxo", "Jumpy", "Jumper", "C3 Aircross", "C5 Aircross", "C-Elysee",
    ],
    "Ford": [
        "Focus", "Fiesta", "Mondeo", "Kuga", "Puma", "EcoSport", "Galaxy",
        "S-Max", "Transit", "Ranger", "Fusion", "C-Max", "Ka", "Escort",
    ],
    "Fiat": [
        "Punto", "Panda", "Bravo", "Stilo", "500", "500L", "500X", "Tipo",
        "Doblo", "Ducato", "Grande Punto", "Idea", "Croma", "Freemont", "Sedici",
    ],
    "Alfa Romeo": ["Giulietta", "MiTo", "Mito", "159", "147", "156", "Brera", "Giulia", "Stelvio", "GT", "Spider"],
    "Lancia": ["Ypsilon", "Delta", "Musa", "Phedra", "Thesis", "Lybra"],
    "Mercedes-Benz": [
        "C-Class", "E-Class", "S-Class", "A-Class", "B-Class", "CLA", "GLA",
        "GLC", "GLE", "ML", "GLK", "Sprinter", "Vito", "Viano", "Citan", "W204",
        "W203", "W205", "W211", "W212", "W176", "W246",
    ],
    "BMW": [
        "Serija 1", "Serija 3", "Serija 5", "Serija 7", "X1", "X3", "X5", "X6",
        "E87", "E81", "E82", "E90", "E91", "F30", "F10", "E46", "E39", "F20",
    ],
    "Toyota": [
        "Corolla", "Auris", "Yaris", "Avensis", "Camry", "Rav4", "RAV4", "C-HR",
        "Prius", "Land Cruiser", "Hilux", "Verso", "Aygo", "Supra",
    ],
    "Honda": ["Civic", "Accord", "CR-V", "CRV", "Jazz", "HR-V", "HRV"],
    "Nissan": ["Qashqai", "Micra", "Juke", "X-Trail", "XTRAIL", "Note", "Almera", "Navara", "Primera"],
    "Mazda": ["Mazda2", "Mazda3", "Mazda6", "CX-3", "CX-5", "CX5", "MX-5", "CX-30"],
    "Hyundai": ["i10", "i20", "i30", "i40", "Tucson", "Santa Fe", "ix35", "Kona", "Getz", "Accent"],
    "Kia": ["Rio", "Ceed", "Cee'd", "Sportage", "Sorento", "Picanto", "Soul", "Stonic", "Venga", "Cerato"],
    "Suzuki": ["Swift", "Vitara", "SX4", "Jimny", "Ignis", "Splash", "Baleno"],
    "Volvo": ["S40", "S60", "S80", "V40", "V50", "V60", "V70", "XC60", "XC90", "XC40"],
    "Mini": ["Cooper", "Countryman", "Clubman", "Cabrio"],
}

# Engine / drivetrain / spec tokens we recognize in titles.
SPEC_KEYWORDS = [
    "TDI", "HDI", "TDCi", "CDI", "TSI", "GDI", "DCI", "SDI", "MPI", "VVT",
    "Quattro", "4Matic", "4Motion", "ABS", "ESP", "Xenon", "LED", "Bi-Xenon",
]

# Search synonyms: map what customers type to what's in the data.
# Keys are lowercase search terms; values are extra terms to add to a listing's
# searchable text (so "kocnice" finds disks/plocice, "pezo" finds Peugeot, etc.)
SEARCH_ALIASES = {
    "pezo": ["peugeot"], "pežo": ["peugeot"],
    "mercedes": ["mercedes-benz", "mercedesbenz"],
    "skoda": ["škoda"], "škoda": ["skoda"],
    "citroen": ["citroën"], "citroën": ["citroen"],
    "kocnica": ["diskovi", "pločice", "plocice", "kočioni", "kocioni", "celjusti", "čeljusti"],
    "kocnice": ["diskovi", "pločice", "plocice", "kočioni", "kocioni"],
    "kočnice": ["diskovi", "pločice", "plocice", "kočioni"],
    "kocioni": ["diskovi", "pločice", "plocice"],
    "disk": ["diskovi", "pločice", "plocice"],
    "plocice": ["pločice", "diskovi"],
    "kocenje": ["kočnice", "diskovi", "pločice"],
    "amortizer": ["amortizeri", "opruge", "ovjes"],
    "amortizeri": ["amortizer", "opruge"],
    "kvacilo": ["kvačilo", "zamajac", "zamajci", "set kvačila"],
    "kvačilo": ["kvacilo", "zamajac", "zamajci"],
    "kvacila": ["kvačila", "zamajci"],
    "lezaj": ["ležaj", "ležajevi", "lezajevi", "glavčina"],
    "ležaj": ["lezaj", "ležajevi", "glavčina"],
    "filter": ["filteri", "ulje", "ulja"],
    "filteri": ["filter", "ulja"],
    "ulje": ["ulja", "filter"],
    "grijač": ["grijac", "grijači", "žarnica", "zarnica"],
    "grijac": ["grijač", "žarnica"],
    "žarnica": ["grijač", "grijac"],
    "zarnica": ["žarnica", "grijač"],
    "remen": ["remenje", "zupčasti", "zupcasti", "kajš", "kajs"],
    "zupcasti": ["zupčasti", "remen", "remenje"],
    "zupčasti": ["zupcasti", "remen"],
    "hladnjak": ["hladnjaci", "kondenzator", "vodeno hlađenje"],
    "turbina": ["turbine", "vakum", "vakumi"],
    "pumpa": ["pumpe", "gorivo", "ulje", "voda"],
    "dizna": ["dizne", "brizgač", "brizgac", "injektor"],
    "dizne": ["dizna", "brizgači", "injektori"],
    "senzor": ["senzori", "osjetnik", "davač"],
    "sijalica": ["sijalice", "svjetla", "xenon", "led", "žarulja"],
    "sijalice": ["sijalica", "svjetla", "xenon"],
    "zglob": ["zglobovi", "homokinetički", "poluosovina"],
    "lafeta": ["lafete", "kugla", "krajnica", "stabilizator", "spona"],
    "nosač": ["nosac", "nosači", "motora", "mjenjača"],
    "klip": ["klipovi", "klipni", "motor"],
    "egr": ["agr", "ventil"],
}


CATEGORY_TEXT = {
    "balasti-za-automobile": "Balasti (otpornici) za ksenonska i LED svjetla, pouzdan zamjenski dio koji sprječava treperenje i greške na instrument tabli.",
    "grijaci-za-automobile": "Grijači (žarnice) za dizel motore, ključni za sigurno i lako paljenje hladnog motora. Dostupni provjereni brendovi.",
    "pumpe-za-automobile": "Pumpe goriva, uljne i vodene pumpe za benzinske i dizel motore, uz savjet o tačnom modelu prema vozilu.",
    "dizne-za-automobile": "Dizne i brizgači za dizel motore, testirani i spremni za ugradnju, za precizan rad i manju potrošnju.",
    "lezajevi-za-automobile": "Ležajevi točkova i glavčine sa i bez senzora ABS-a, kvalitetnih brendova za tihu i sigurnu vožnju.",
    "senzori-za-automobile": "Senzori za vozila — pritisak, temperatura, ABS i drugi, za tačan rad motora i sistema.",
    "remenovi-za-automobile": "Remenovi i setovi zupčastog i pomoćnog remenja sa zatezačima, za pouzdan rad motora.",
    "ostali-dijelovi-za-automobile": "Razni rezervni dijelovi za putnička vozila, uz stručnu pomoć pri odabiru odgovarajućeg dijela.",
    "diskovi-i-plocice-za-automobile": "Kočioni diskovi i pločice za sigurno zaustavljanje vozila, najkvalitetnijih brendova.",
    "vakumi-turbina-za-automobile": "Vakum turbine i pripadajući dijelovi za pravilan rad motora i snagu vozila.",
    "sijalice-za-automobile": "Sijalice i xenon/KED svjetla provjerenih proizvođača za bolju vidljivost i sigurnost.",
    "hladnjaci-za-automobile": "Hladnjaci vode i klime za stabilnu temperaturu motora i efikasan rad klima uređaja.",
    "klipovi-za-automobile": "Klipovi i klipni sklopovi za remont motora, za dugotrajan i pouzdan rad.",
}

DEFAULT_CATEGORY_TEXT = "Rezervni dijelovi za putnička vozila, uz stručnu pomoć pri odabiru i provjeru kompatibilnosti prema VIN broju."

# Map OLX category slugs into logical families, with clean display names.
# slug -> (family, clean_name, icon)
CATEGORY_INFO = {
    "diskovi-i-plocice-za-automobile": ("Kočioni sistem", "Kočioni diskovi i pločice", "brake"),
    "remenovi-za-automobile": ("Motor", "Remenovi i setovi", "engine"),
    "grijaci-za-automobile": ("Motor", "Grijači (žarnice)", "electric"),
    "dizne-za-automobile": ("Motor", "Dizne i brizgači", "oil"),
    "pumpe-za-automobile": ("Motor", "Pumpe", "oil"),
    "vakumi-turbina-za-automobile": ("Motor", "Turbine i vakumi", "sensor"),
    "klipovi-za-automobile": ("Motor", "Klipovi i motorni sklopovi", "engine"),
    "lezajevi-za-automobile": ("Ovjes i prijenos", "Ležajevi točkova", "suspension"),
    "balasti-za-automobile": ("Elektrika i svjetla", "Balasti i xenon", "electric"),
    "sijalice-za-automobile": ("Elektrika i svjetla", "Sijalice i svjetla", "electric"),
    "senzori-za-automobile": ("Elektrika i svjetla", "Senzori", "sensor"),
    "hladnjaci-za-automobile": ("Hlađenje i klima", "Hladnjaci i klima", "cooling"),
    "ostali-dijelovi-za-automobile": ("Ostalo", "Ostali dijelovi", "box"),
}
# Fallback family order for display on the homepage
FAMILY_ORDER = [
    "Motor",
    "Kočioni sistem",
    "Ovjes i prijenos",
    "Hlađenje i klima",
    "Elektrika i svjetla",
    "Ostalo",
]


def category_meta(cat_slug, cat_name):
    """Return (family, clean_name, icon) for a category slug."""
    info = CATEGORY_INFO.get(cat_slug)
    if info:
        return info
    # Fallback: strip the trailing "...za automobile/zube" boilerplate
    clean = re.sub(r"\s*(za automobil[ea]|za vozila)\s*$", "", cat_name, flags=re.IGNORECASE).strip()
    return ("Ostalo", clean or cat_name, "box")


# Hand-drawn minimal line icons (24x24, currentColor). No external assets.
ICON_PATHS = {
    "search": '<circle cx="11" cy="11" r="7"/><line x1="16.5" y1="16.5" x2="21" y2="21"/>',
    "pin": '<path d="M12 22s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5.2l3.4 2"/>',
    "phone": '<path d="M5 4h3.2l1.6 4-2 1.4a12 12 0 0 0 5.8 5.8l1.4-2 4 1.6V20a2 2 0 0 1-2.2 2A16 16 0 0 1 3 6.2 2 2 0 0 1 5 4z"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 6.5 12 13l8.5-6.5"/>',
    "check": '<path d="M4 12.5 9 17.5 20 6.5"/>',
    "truck": '<rect x="2" y="7" width="12" height="9" rx="1.4"/><path d="M14 10h4l3 3v3h-7z"/><circle cx="7" cy="18.5" r="1.8"/><circle cx="17.5" cy="18.5" r="1.8"/>',
    "chat": '<path d="M4 5h16a1.5 1.5 0 0 1 1.5 1.5v8A1.5 1.5 0 0 1 20 16H9l-4 3.2V16H4A1.5 1.5 0 0 1 2.5 14.5v-8A1.5 1.5 0 0 1 4 5z"/>',
    "arrow-right": '<path d="M4 12h15"/><path d="M13 6l6 6-6 6"/>',
    "arrow-left": '<path d="M20 12H5"/><path d="M11 6l-6 6 6 6"/>',
    "box": '<path d="M12 2.8 21 7v10l-9 4.2L3 17V7z"/><path d="M3 7l9 4.2L21 7"/><path d="M12 11.2V21"/>',
    "engine": '<path d="M4 10h2V8h4V6h5v2h2l3 3v6h-2v2H7v-2H4z"/><path d="M10 12h6v3h-6z"/>',
    "brake": '<circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r="3"/><path d="M12 4.5v3M12 16.5v3M4.5 12h3M16.5 12h3"/>',
    "suspension": '<path d="M12 3v3"/><path d="M9 7h6M9 10h6M9 13h6M9 16h6"/><path d="M12 18v3"/>',
    "cooling": '<path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z"/><path d="M12 7v10M8 9l8 6M16 9l-8 6"/>',
    "electric": '<path d="M13 2 4 14h6l-1 8 9-12h-6z"/>',
    "oil": '<path d="M6 9h7l3-2.4V5H8L5 7.2V9z"/><path d="M6 9v9a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2V9z"/>',
    "sensor": '<circle cx="12" cy="12" r="2.2"/><path d="M7.5 7.5a6 6 0 0 0 0 9M16.5 7.5a6 6 0 0 1 0 9"/>',
    "gauge": '<path d="M4 15a8 8 0 1 1 16 0"/><path d="M12 15l4-4"/><circle cx="12" cy="15" r="1.4"/>',
    # Social / business brand marks (filled icons — handled separately)
}


# Filled brand icons for social links (single-path, 24x24).
SOCIAL_ICONS = {
    "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.2" cy="6.8" r="1.1" fill="{c}" stroke="none"/>',
    "facebook": '<path d="M14 8.5h2.2V5.7H14c-2 0-3.4 1.4-3.4 3.6v1.8H8.2v2.8h2.4V21h2.9v-7.1h2.3l.4-2.8h-2.7V9.6c0-.7.4-1.1 1.1-1.1z"/>',
    "viber": '<path d="M12 2.5c-4.8 0-8 3.2-8 7.7 0 2.3.9 4.3 2.5 5.7v3.4l3.1-1.9c.7.1 1.5.2 2.4.2 4.8 0 8-3.2 8-7.7S16.8 2.5 12 2.5zm-.3 12.4c-.5-.1-1.5-.5-2.4-1.3-.9-.8-1.3-1.8-1.4-2.2-.1-.4.3-.7.5-.9l.5-.4c.2-.1.4-.1.5.1l.7 1.1c.1.2.1.3 0 .5l-.4.5c.4.7 1 1.3 1.7 1.7l.5-.4c.2-.1.3-.1.5 0l1.1.7c.2.1.2.3.1.5l-.4.5c-.2.2-.5.6-.9.5z"/>',
    "olx": '<path d="M5 6.2C3 6.2 1.5 7.8 1.5 9.8S3 13.4 5 13.4 8.5 11.8 8.5 9.8 7 6.2 5 6.2zm0 5.3c-1 0-1.7-.8-1.7-1.7S4 8.1 5 8.1s1.7.8 1.7 1.7S6 11.5 5 11.5z"/><circle cx="12" cy="9.8" r="1.7"/><path d="M19 6.2c-2 0-3.5 1.6-3.5 3.6s1.5 3.6 3.5 3.6 3.5-1.6 3.5-3.6S21 6.2 19 6.2zm0 5.3c-1 0-1.7-.8-1.7-1.7s.7-1.7 1.7-1.7 1.7.8 1.7 1.7-.7 1.7-1.7 1.7z"/><path d="M5 16.5h14v1.3H5z"/>',
}


def social_icon(name, size=20, color="currentColor"):
    path = SOCIAL_ICONS.get(name, SOCIAL_ICONS["olx"]).replace("{c}", color)
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{path}</svg>')


def viber_img(size=18, cls="viber-ico"):
    """Official Viber logo from src/img/viber.svg, rendered as an <img>.
    Use with a modifier class to recolor (e.g. inverted to white on purple)."""
    return f'<img class="{cls}" src="/src/img/viber.svg" alt="" width="{size}" height="{size}" />'


def olx_img(size=20, cls="olx-ico"):
    """Official OLX logo from src/img/olx.svg, rendered as an <img>."""
    return f'<img class="{cls}" src="/src/img/olx.svg" alt="OLX" width="{size}" height="{size}" />'




def icon(name, cls="ico", size=20):
    path = ICON_PATHS.get(name, ICON_PATHS["box"])
    return (f'<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{path}</svg>')




# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def e(value):
    """HTML-escape."""
    if value is None:
        return ""
    return html.escape(str(value))


def load_listings():
    listings = []
    for path in sorted(glob.glob(os.path.join(DATA_DIR, "*", "data.json"))):
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        if not data.get("title"):
            continue
        listings.append(data)
    return listings


def strip_html(value):
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", value)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def category_of(listing):
    cat = listing.get("category") or {}
    slug = cat.get("slug") or "ostalo"
    name = cat.get("name") or "Ostali dijelovi"
    return slug, name


def brand_tokens(title):
    """Best-effort extraction of car brands mentioned in a title."""
    found = []
    for brand in KNOWN_BRANDS:
        if re.search(r"\b" + re.escape(brand) + r"\b", title, re.IGNORECASE):
            found.append(brand)
    # De-duplicate aliases (VW / Volkswagen, Pezo / Peugeot, Skoda / Škoda)
    aliases = {
        "VW": "Volkswagen",
        "Skoda": "Škoda",
        "Pezo": "Peugeot",
        "Citroen": "Citroën",
        "Mercedes": "Mercedes-Benz",
    }
    normalized = []
    for b in found:
        n = aliases.get(b, b)
        if n not in normalized:
            normalized.append(n)
    return normalized


def engine_tokens(title):
    """Extract engine displacement / code hints such as 1.9 TDI, 2.0 HDI."""
    return re.findall(r"\b\d\.\d(?:\s?(?:TDI|HDI|TDCi|CDI|TSI|GDI|DCI|SDI))?", title, re.IGNORECASE)


def detect_brands(listing):
    """Full brand detection: explicit brand field + title words + model→brand map."""
    result = []

    def add(brand):
        if brand and brand not in result:
            result.append(brand)

    # 1. Explicit structured brand field (name / slug)
    field = listing.get("brand")
    if isinstance(field, dict):
        name = field.get("name")
        slug = (field.get("slug") or "").lower()
        for canonical, (cslug, cname) in BRAND_SLUGS.items():
            if (name and name.lower() == canonical.lower()) or slug == cslug:
                add(canonical)
                break
        else:
            # Map a few known odd slugs in the data
            slug_map = {"vw": "Volkswagen", "golf": "Volkswagen", "silvercrest": None, "philips": None}
            mapped = slug_map.get(slug)
            if mapped:
                add(mapped)
    elif isinstance(field, str) and field:
        for canonical in BRAND_SLUGS:
            if field.lower() == canonical.lower():
                add(canonical)
                break

    # 2. Titles / descriptions mentioning a brand name
    title = listing.get("title") or ""
    for brand in brand_tokens(title):
        add(brand)

    # 3. Model / codename detection
    haystack = title
    for brand, models in MODEL_TO_BRAND.items():
        for model in models:
            if re.search(r"\b" + re.escape(model) + r"\b", haystack):
                add(brand)
                break

    return result


def spec_tokens(title):
    return [s for s in SPEC_KEYWORDS if re.search(r"\b" + re.escape(s) + r"\b", title, re.IGNORECASE)]


def attr_map(listing):
    out = {}
    for a in listing.get("attributes") or []:
        name = a.get("name")
        value = a.get("value")
        if name and value not in (None, "", "false", "False"):
            out[name] = value
    return out


def part_type(title):
    """Short part-type phrase inferred from the title for the description."""
    t = title.lower()
    patterns = [
        (r"zupčast|zupcast|remen", "set zupčastog remena"),
        (r"grijač|grijac|žarnic|zarnic", "grijač (žarnica)"),
        (r"balast|trafo", "balast (otpornik) za svjetla"),
        (r"dizn|brizgač|brizgac|injektor", "dizna (brizgač)"),
        (r"pumpa|pump", "pumpa"),
        (r"ležaj|lezaj|glavčin|glavcin", "ležaj točka"),
        (r"senzor|osjetnik", "senzor"),
        (r"disk|pločic|plocic", "kočioni disk / pločica"),
        (r"turbin", "turbina"),
        (r"sijalic|sijal|svjetl|svetl|xenon|led", "svjetlosna oprema"),
        (r"hladnjak", "hladnjak"),
        (r"klip", "klip / klipni sklop"),
        (r"egr|agr", "EGR ventil"),
        (r"kvačil|kvacil|zamajac", "set kvačila / zamajac"),
        (r"amortizer|oprug|ovjes", "amortizer / ovjes"),
        (r"zglob|homokinet|poluosovin", "kinetički zglob"),
        (r"lafet|kugl|krajnic|stabilizator|spon", "dio ovjesa / upravljača"),
        (r"nosač|nosac|nosa", "nosač"),
    ]
    for rx, label in patterns:
        if re.search(rx, t):
            return label
    return "auto-dio"


def build_description(listing):
    """Part-specific description built from the listing's real data + attributes."""
    title = listing["title"].strip()
    cat_slug, cat_name = category_of(listing)
    brands = detect_brands(listing)
    engines = sorted(set(engine_tokens(title)))
    specs_tokens = spec_tokens(title)
    attrs = attr_map(listing)
    pt = part_type(title)

    sentences = []

    # Opening — part-specific, mentions the part type and shop.
    if brands:
        models_txt = ", ".join(brands)
        sentences.append(
            f"{title} je {pt} namijenjen za vozila marke {models_txt}, "
            f"dostupan u prodavnici {SITE_NAME} u {CITY}."
        )
    else:
        sentences.append(
            f"{title} — {pt} iz asortimana prodavnice {SITE_NAME} u {CITY}."
        )

    # Technical details from the title.
    detail_bits = []
    if engines:
        detail_bits.append("motore " + ", ".join(engines))
    if specs_tokens:
        detail_bits.append("oznake " + ", ".join(specs_tokens))
    if detail_bits:
        sentences.append("Odgovara za " + " i ".join(detail_bits) + ".")

    # Fill in facts from real listing attributes.
    attr_sentences = []
    if attrs.get("Fabrički/Originalni") in ("true", True) or attrs.get("Fabričke/Originalne") in ("true", True):
        attr_sentences.append("Riječ je o fabričkom/originalnom dijelu.")
    elif attrs.get("Fabrički/Originalni") not in (None,):
        attr_sentences.append("Dio je zamjenski (aftermarket) kvaliteta, provjerenog proizvođača.")
    if attrs.get("Komplet") in ("true", True):
        attr_sentences.append("Prodaje se kao kompletan set.")
    if attrs.get("Vrsta"):
        attr_sentences.append(f"Vrsta: {attrs['Vrsta']}.")
    if attrs.get("Strana"):
        attr_sentences.append(f"Strana ugradnje: {attrs['Strana']}.")
    if attrs.get("Perforirani") in ("true", True):
        attr_sentences.append("Perforirana izvedba.")
    sentences.extend(attr_sentences)

    # Category context.
    sentences.append(CATEGORY_TEXT.get(cat_slug, DEFAULT_CATEGORY_TEXT))

    # Compatibility + CTA.
    sentences.append(
        "Tačnu kompatibilnost provjeravamo prema VIN broju vozila ili fotografiji "
        f"starog dijela. Pošaljite poruku putem Vibera na {PHONE_DISPLAY} i javljamo se odmah."
    )
    return " ".join(sentences)


VIBER_NUMBER = "38765030222"          # Viber expects international without '+'
VIBER_NUMBER_PLUS = "%2B38765030222"  # URL-encoded + for tel-style use


def viber_message(listing):
    """Predefined Viber/contact message for a specific part, with a fill-in prompt."""
    return (
        f"Dobar dan, imam pitanje u vezi: {listing['title']}.\n\n"
        "Moj model auta, kilovati i godište je:"
    )


def viber_link(listing):
    """Viber web link with a prefilled message (draft).
    Uses https://viber.me/<number>?draft=... which opens in any browser and
    redirects into Viber with the message already typed in the input box."""
    from urllib.parse import quote
    return f"https://viber.me/{VIBER_NUMBER}?draft={quote(viber_message(listing))}"


GENERIC_VIBER_MSG = (
    "Dobar dan, imam pitanje u vezi auto dijelova.\n\n"
    "Moj model auta, kilovati i godište je:"
)


def viber_link_generic():
    from urllib.parse import quote
    return f"https://viber.me/{VIBER_NUMBER}?draft={quote(GENERIC_VIBER_MSG)}"


def meta_description(listing):
    """SEO meta description: unique, keyword-rich, within ~155 chars when possible."""
    title = listing["title"]
    brands = detect_brands(listing)
    price = listing.get("display_price")
    brand_txt = (" za " + ", ".join(brands)) if brands else ""
    price_txt = f" Cijena {price}." if price else ""
    core = (
        f"{title}{brand_txt}. Auto dio iz prodavnice {SITE_NAME} {CITY}, "
        f"dostava širom BiH.{price_txt} Provjerite dostupnost na {PHONE_DISPLAY}."
    )
    return core[:300]


def seo_keywords(listing):
    cat_slug, cat_name = category_of(listing)
    brands = detect_brands(listing)
    engines = sorted(set(engine_tokens(listing["title"])))
    base = [listing["title"], cat_name, f"auto dijelovi {CITY}", f"auto dijelovi Rikambi"]
    base += [f"{b} dijelovi" for b in brands]
    base += [f"{b} auto dijelovi {CITY}" for b in brands]
    base += engines
    base += ["auto otpad Bijeljina", "rezervni dijelovi Bijeljina", "isporuka BiH"]
    # de-dup, keep order
    seen = []
    for k in base:
        if k and k not in seen:
            seen.append(k)
    return seen


def breadcrumb_jsonld(trail):
    """trail: list of (name, url_path or None for current)."""
    items = []
    for i, (name, path) in enumerate(trail, start=1):
        item = {"@type": "ListItem", "position": i, "name": name}
        if path:
            item["item"] = BASE_URL + path
        items.append(item)
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": items,
    }


def listing_slug(listing):
    slug = listing.get("slug")
    if not slug:
        slug = re.sub(r"[^a-z0-9]+", "-", listing["title"].lower()).strip("-")
        slug = f"{slug}-{listing['id']}"
    return slug


def listing_images(listing):
    """Return local image URLs (copied), falling back to remote then logo."""
    listing_id = str(listing["id"])
    local_dir = os.path.join(SITE_IMG_DIR, listing_id)
    urls = []
    if os.path.isdir(local_dir):
        for name in sorted(os.listdir(local_dir)):
            if name.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                urls.append(f"/src/img/l/{listing_id}/{name}")
    if not urls:
        for remote in listing.get("images") or []:
            urls.append(remote)
    return urls


def copy_images(listing):
    """Copy published images for a listing. Prefer the edited (watermarked)
    images from _raw_edited; fall back to _raw. Only images are ever copied
    into the site — data.json is never published."""
    listing_id = str(listing["id"])
    dst_dir = os.path.join(SITE_IMG_DIR, listing_id)
    edited_dir = os.path.join(EDITED_IMG_DIR, listing_id)
    raw_dir = os.path.join(DATA_DIR, listing_id)

    src_dir = edited_dir if os.path.isdir(edited_dir) else raw_dir
    if not os.path.isdir(src_dir):
        return
    os.makedirs(dst_dir, exist_ok=True)
    for name in os.listdir(src_dir):
        if name.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            src = os.path.join(src_dir, name)
            dst = os.path.join(dst_dir, name)
            if not os.path.exists(dst) or os.path.getmtime(src) > os.path.getmtime(dst):
                shutil.copy2(src, dst)


# --------------------------------------------------------------------------
# HTML rendering
# --------------------------------------------------------------------------

def brand_logo_url(slug):
    """Return the local logo path if one exists in src/img/brands/, else None."""
    folder = os.path.join(ROOT, "src", "img", "brands")
    if os.path.isdir(folder):
        for ext in (".svg", ".png", ".webp", ".jpg", ".jpeg"):
            if os.path.exists(os.path.join(folder, slug + ext)):
                return f"/src/img/brands/{slug}{ext}"
    return None


def brand_tile_html(slug, name, count=None):
    """A brand tile: shows the logo image if available, otherwise styled text."""
    logo = brand_logo_url(slug)
    count_html = f'<span class="brand-tile-count">{count} artikala</span>' if count else ""
    if logo:
        inner = (
            f'<span class="brand-logo-box"><img src="{e(logo)}" alt="{e(name)} logo" width="88" height="52" loading="lazy" /></span>'
            f'<span class="brand-tile-name">{e(name)}</span>'
        )
    else:
        inner = (
            f'<span class="brand-tile-text">{e(name)}</span>'
            f'<span class="brand-tile-name">Dijelovi</span>'
        )
    return f'<a class="brand-tile brand-tile-{"logo" if logo else "text"}" href="/marka/{e(slug)}/">{inner}{count_html}</a>'


def build_search_index(listings, images_by_id):
    """Compact JSON search index written to /search-index.json."""
    items = []
    for l in listings:
        img = (images_by_id.get(l["id"]) or [None])[0] or "/src/img/logo.png"
        brands = detect_brands(l)
        cat_slug, cat_name = category_of(l)
        engines = sorted(set(engine_tokens(l["title"])))
        text = " ".join([
            l["title"], " ".join(brands), cat_name,
            " ".join(engines), " ".join(spec_tokens(l["title"])),
        ]).lower()
        # fold diacritics so "kocnice" matches "kočnice"
        fold = (text.replace("č", "c").replace("ć", "c").replace("š", "s")
                    .replace("ž", "z").replace("đ", "d"))
        items.append({
            "i": str(l["id"]),
            "t": l["title"],
            "u": f"/dio/{listing_slug(l)}/",
            "p": l.get("display_price") or "",
            "m": img,
            "b": [BRAND_SLUGS[b][0] for b in brands if b in BRAND_SLUGS],
            "c": cat_slug,
            "s": fold,
        })
    return {"items": items, "aliases": SEARCH_ALIASES}


def home_search_block():
    """Homepage search box — fetches the lazy JSON index via shared search.js."""
    return """<section class="home-search">
  <h2>Pretražite dio</h2>
  <p class="home-sub">Ukucajte npr. <em>golf 4 5</em>, <em>kvačilo passat</em> ili <em>1.9 tdi</em>.</p>
  <form class="home-search-box" action="/pretraga/" method="get" role="search">
    <input type="search" name="q" id="home-search-input" placeholder="Pretraži dio, model ili motor…" autocomplete="off" aria-label="Pretraga dijelova" />
    <button type="submit" class="home-search-submit" aria-label="Traži">Traži</button>
  </form>
  <div id="home-search-results" class="search-results" hidden></div>
</section>
<script src="/src/js/search.js"></script>
<script>
(function () {
  var RikambiSearch = window.RikambiSearch;
  var input = document.getElementById('home-search-input');
  var results = document.getElementById('home-search-results');
  if (!input || !RikambiSearch) return;
  RikambiSearch.attach({
    input: input,
    results: results,
    form: input.form,
    limit: 24,
    onMore: function () {
      window.location.href = '/pretraga/?q=' + encodeURIComponent(input.value);
    }
  });
})();
</script>"""



def page_shell(*, title, description, canonical, og_image, body, jsonld="", active="", keywords=None, body_class=""):
    nav = (
        f'<a class="nav-link{" active" if active == "katalog" else ""}" href="/katalog/">Katalog</a>'
        f'<a class="nav-link{" active" if active == "marke" else ""}" href="/marke/">Marke</a>'
        f'<a class="nav-link" href="/#o-nama">O nama</a>'
        f'<a class="nav-link" href="/#faq">Pitanja</a>'
        f'<a class="nav-link" href="/uslovi-koriscenja/">Uslovi</a>'
    )
    kw = ""
    if keywords:
        kw = f'<meta name="keywords" content="{e(", ".join(keywords))}" />'
    return f"""<!DOCTYPE html>
<html lang="bs">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
<link rel="icon" href="/src/img/logo.svg" type="image/svg+xml" />
<!-- Google Tag Manager -->
<script>(function(w,d,s,l,i){{w[l]=w[l]||[];w[l].push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);}})(window,document,'script','dataLayer','{GTM_ID}');</script>
<!-- End Google Tag Manager -->
<title>{e(title)}</title>
<meta name="description" content="{e(description)}" />
{kw}
<link rel="canonical" href="{e(canonical)}" />
<meta property="og:title" content="{e(title)}" />
<meta property="og:description" content="{e(description)}" />
<meta property="og:type" content="website" />
<meta property="og:url" content="{e(canonical)}" />
<meta property="og:image" content="{e(og_image)}" />
<meta property="og:site_name" content="{e(SITE_NAME)}" />
<meta property="og:locale" content="bs_BA" />
<meta name="twitter:card" content="summary_large_image" />
{FONT_LINK}
<link href="/src/style/catalog.css" rel="stylesheet" />
{jsonld}
</head>
<body class="{e(body_class)}">
<!-- Google Tag Manager (noscript) -->
<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={GTM_ID}" height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>
<!-- End Google Tag Manager (noscript) -->
<header class="site-header">
  <a class="brand" href="/">
    <img class="brand-logo" src="/src/img/logo_transparent.png" alt="{e(SITE_NAME)} — logo" />
    <span class="brand-text">
      <span class="brand-mark">RIKAMBI</span>
      <span class="brand-sub">Auto dijelovi · {e(CITY)}</span>
    </span>
  </a>
  <form class="header-search" action="/pretraga/" method="get" role="search">
    <input type="search" name="q" id="header-search-input" placeholder="Pretraži dio, model, motor…" autocomplete="off" aria-label="Pretraga" />
    <button type="submit" aria-label="Traži">{icon('search', cls='ico', size=18)}</button>
    <div class="header-search-results search-results" id="header-search-results" hidden></div>
  </form>
  <nav class="site-nav" id="site-nav">{nav}</nav>
  <div class="header-actions">
    <button type="button" class="icon-btn search-toggle" id="search-toggle" aria-label="Pretraga">{icon('search', cls='ico', size=20)}</button>
    <a class="call-btn" href="tel:{PHONE_TEL}">{icon('phone', cls='ico', size=18)}<span class="call-text">{e(PHONE_DISPLAY)}</span></a>
    <button type="button" class="icon-btn menu-toggle" id="menu-toggle" aria-label="Meni" aria-expanded="false">
      <span class="menu-bars"><i></i><i></i><i></i></span>
    </button>
  </div>
</header>
<div class="mobile-menu-backdrop" id="mobile-menu-backdrop"></div>
<main>
{body}
</main>
<div class="mobile-call">
  <a class="mobile-call-btn mobile-call-phone" href="tel:{PHONE_TEL}">{icon('phone', cls='ico', size=18)} <span>Pozovi</span></a>
  <a class="mobile-call-btn mobile-call-viber" href="{e(viber_link_generic())}" data-viber="{e(GENERIC_VIBER_MSG)}" target="_blank" rel="noopener">{viber_img(18, 'viber-ico')} <span>Viber</span></a>
</div>
<script src="/src/js/search.js"></script>
<script src="/src/js/contact.js"></script>
<script>
(function () {{
  // Mobile: toggle the collapsible nav menu and the search field.
  var menuBtn = document.getElementById('menu-toggle');
  var nav = document.getElementById('site-nav');
  var backdrop = document.getElementById('mobile-menu-backdrop');
  var header = document.querySelector('.site-header');
  var searchToggle = document.getElementById('search-toggle');
  function closeMenu() {{
    if (!nav) return;
    nav.classList.remove('open');
    if (header) header.classList.remove('search-open');
    if (backdrop) backdrop.classList.remove('show');
    if (menuBtn) menuBtn.setAttribute('aria-expanded', 'false');
  }}
  if (menuBtn && nav) {{
    menuBtn.addEventListener('click', function () {{
      var open = nav.classList.toggle('open');
      menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (backdrop) backdrop.classList.toggle('show', open);
    }});
  }}
  if (backdrop) backdrop.addEventListener('click', closeMenu);
  if (searchToggle && header) {{
    searchToggle.addEventListener('click', function () {{
      var open = header.classList.toggle('search-open');
      if (open) {{
        var inp = document.getElementById('header-search-input');
        if (inp) inp.focus();
      }}
    }});
  }}
  document.querySelectorAll('.site-nav .nav-link').forEach(function (l) {{
    l.addEventListener('click', closeMenu);
  }});
}})();
</script>
<script>
(function () {{
  var S = window.RikambiSearch;
  if (!S) return;
  var headerInput = document.getElementById('header-search-input');
  if (headerInput) {{
    S.attach({{ input: headerInput, results: document.getElementById('header-search-results'),
      form: headerInput.form, limit: 8 }});
  }}
  var heroInput = document.getElementById('home-search-input');
  if (heroInput) {{
    S.attach({{ input: heroInput, results: document.getElementById('home-search-results'),
      form: heroInput.form, limit: 10 }});
  }}
}})();
</script>
<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-cols">
      <div class="footer-col">
        <div class="footer-brand">
          <img src="/src/img/logo_transparent.png" alt="{e(SITE_NAME)}" width="40" height="40" />
          <span>Auto dijelovi<br />RIKAMBI</span>
        </div>
        <p class="footer-muted">Prodaja auto dijelova u Bijeljini već tri decenije. Isporuka širom Bosne i Hercegovine.</p>
      </div>
      <div class="footer-col">
        <h4>Kontakt</h4>
        <a class="footer-line" href="tel:{PHONE_TEL}">{icon('phone', size=17)} {e(PHONE_DISPLAY)}</a>
        <a class="footer-line" href="mailto:{EMAIL}">{icon('mail', size=17)} {e(EMAIL)}</a>
        <span class="footer-line">{icon('pin', size=17)} {e(ADDRESS)}</span>
        <span class="footer-line">{icon('clock', size=17)} Pon–pet 08–19 · Sub 08–15</span>
      </div>
      <div class="footer-col">
        <h4>Pratite nas</h4>
        <div class="footer-social">
          <a href="{OLX}" rel="noopener" target="_blank" aria-label="OLX">{olx_img(20, 'olx-ico footer-olx')}</a>
          <a href="{INSTAGRAM}" rel="noopener" target="_blank" aria-label="Instagram">{social_icon('instagram', 20)}</a>
          <a href="{e(viber_link_generic())}" target="_blank" rel="noopener" aria-label="Viber">{viber_img(20, 'viber-ico footer-viber')}</a>
          <a href="mailto:{EMAIL}" aria-label="E-mail">{icon('mail', size=20)}</a>
        </div>
        <p class="footer-muted">Pratite nas za novosti i ponude.</p>
      </div>
    </div>
    <p class="copyright">Copyright © <span id="yr"></span> {e(SITE_NAME)}. Sva prava zadržana. Sadržaj je zaštićen autorskim pravom; kopiranje bez dozvole nije dozvoljeno.</p>
  </div>
</footer>
<script>document.getElementById('yr').textContent=new Date().getFullYear();</script>
</body>
</html>
"""


def card_html(listing, images, lazy=True):
    slug = listing_slug(listing)
    url = f"/dio/{slug}/"
    img = images[0] if images else "/src/img/logo.png"
    price = listing.get("display_price") or "Cijena na upit"
    loading = ' loading="lazy"' if lazy else ""
    brands = detect_brands(listing)
    cat_slug, cat_name = category_of(listing)
    brand_slugs = " ".join(
        BRAND_SLUGS[b][0] for b in brands if b in BRAND_SLUGS
    )
    search_key = e((listing["title"] + " " + " ".join(brands) + " " + cat_name).lower())
    return f"""<article class="card" data-category="{e(cat_slug)}" data-brand="{e(brand_slugs)}" data-search="{search_key}">
  <a class="card-media" href="{url}">
    <img src="{e(img)}" alt="{e(listing['title'])}"{loading} />
  </a>
  <div class="card-body">
    <h3 class="card-title"><a href="{url}">{e(listing['title'])}</a></h3>
    <p class="card-price">{e(price)}</p>
    <p class="card-note">Provjerite dostupnost</p>
    <div class="card-actions">
      <a class="card-call" href="tel:{PHONE_TEL}">Pozovi</a>
      <a class="card-viber" href="{e(viber_link(listing))}" data-viber="{e(viber_message(listing))}" target="_blank" rel="noopener">{viber_img(15, 'viber-ico')} Viber</a>
    </div>
  </div>
</article>"""


def render_listing_page(listing):
    slug = listing_slug(listing)
    cat_slug, cat_name = category_of(listing)
    images = listing_images(listing)
    canonical = f"{BASE_URL}/dio/{slug}/"
    title = f"{listing['title']} | {SITE_NAME}"
    desc = meta_description(listing)
    og_image = images[0] if images else f"{BASE_URL}/src/img/logo.png"
    if og_image.startswith("/"):
        og_image = BASE_URL + og_image

    price = listing.get("display_price")
    avail = listing.get("available")
    avail_txt = "Provjerite dostupnost" if not avail else "Na stanju"
    state_map = {"new": "Novo", "used": "Polovno"}
    state = state_map.get(listing.get("state"), "")
    brands = detect_brands(listing)
    engines = sorted(set(engine_tokens(listing["title"])))
    attrs = attr_map(listing)

    imgs = images if images else ["/src/img/logo.png"]
    total = len(imgs)
    thumbs = "".join(
        f'<button type="button" class="gallery-thumb{" active" if i == 0 else ""}" '
        f'data-full="{e(src)}" data-index="{i}">'
        f'<img src="{e(src)}" alt="{e(listing["title"])} — {i + 1}" loading="lazy" /></button>'
        for i, src in enumerate(imgs)
    )
    gallery = f"""<div class="gallery-viewer">
  <button type="button" class="gallery-main" id="gallery-main" data-full="{e(imgs[0])}">
    <img src="{e(imgs[0])}" alt="{e(listing['title'])}" id="gallery-main-img" />
    <span class="gallery-counter" id="gallery-counter">1 / {total}</span>
  </button>
  <div class="gallery-thumbs" id="gallery-thumbs">{thumbs}</div>
</div>"""

    specs = []
    if brands:
        specs.append(("Marka vozila", ", ".join(brands)))
    if engines:
        specs.append(("Motor", ", ".join(engines)))
    specs.append(("Kategorija", cat_name))
    if state:
        specs.append(("Stanje", state))
    for k, v in attrs.items():
        if k in ("Komplet", "Fabrički/Originalni", "Fabričke/Originalne", "Perforirani"):
            v = "Da" if str(v).lower() == "true" else v
        specs.append((k, v))
    specs_html = "".join(
        f"<div class=\"spec\"><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in specs
    )

    # Brand links (for internal linking + SEO)
    brand_links = ""
    if brands:
        anchors = []
        for b in brands:
            slugb, nameb = BRAND_SLUGS.get(b, (None, b))
            if slugb:
                anchors.append(f'<a href="/marka/{slugb}/{cat_slug}/">{e(nameb)} {e(cat_name.lower())}</a>')
        if anchors:
            brand_links = '<p class="brand-links">Pogledaj i: ' + " · ".join(anchors) + "</p>"

    breadcrumb = (
        f'<nav class="breadcrumb"><a href="/">Početna</a> / '
        f'<a href="/katalog/">Katalog</a> / '
        f'<a href="/kategorija/{e(cat_slug)}/">{e(cat_name)}</a></nav>'
    )

    trail = [("Početna", "/"), ("Katalog", "/katalog/"), (cat_name, f"/kategorija/{cat_slug}/"), (listing["title"], None)]
    crumb_ld = breadcrumb_jsonld(trail)

    vmsg = viber_message(listing)
    vlink = viber_link(listing)

    product_jsonld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": listing["title"],
        "description": build_description(listing),
        "category": cat_name,
        "sku": str(listing["id"]),
        "url": canonical,
        "brand": {"@type": "Brand", "name": brands[0] if brands else SITE_NAME},
    }
    if images:
        product_jsonld["image"] = [
            (BASE_URL + s) if s.startswith("/") else s for s in images
        ]
    offer = {
        "@type": "Offer",
        "url": canonical,
        "priceCurrency": "BAM",
        "availability": "https://schema.org/InStock" if avail else "https://schema.org/PreOrder",
        "seller": {"@type": "AutoPartsStore", "name": SITE_NAME},
    }
    if price:
        m = re.search(r"[\d.,]+", price)
        if m:
            offer["price"] = m.group(0).replace(".", "").replace(",", ".").rstrip(".")
    product_jsonld["offers"] = offer
    jsonld = (
        '<script type="application/ld+json">'
        + json.dumps(product_jsonld, ensure_ascii=False)
        + "</script>"
        + '<script type="application/ld+json">'
        + json.dumps(crumb_ld, ensure_ascii=False)
        + "</script>"
    )

    body = f"""{breadcrumb}
<article class="listing">
  <div class="listing-gallery">{gallery}</div>
  <div class="listing-info">
    <h1>{e(listing['title'])}</h1>
    <p class="listing-price">{e(price or 'Cijena na upit')}</p>
    <p class="listing-avail">{e(avail_txt)}</p>
    <div class="cta-row">
      <a class="btn-primary btn-viber" href="{e(vlink)}" data-viber="{e(vmsg)}" target="_blank" rel="noopener">{viber_img(18, 'viber-ico')} Viber poruka</a>
      <a class="btn-secondary" href="tel:{PHONE_TEL}">{icon('phone', size=17)} Pozovi: {e(PHONE_DISPLAY)}</a>
    </div>
    {brand_links}
    <dl class="specs">{specs_html}</dl>
    <h2>Opis</h2>
    <p class="listing-desc">{e(build_description(listing))}</p>
    <h2>Provjera kompatibilnosti</h2>
    <p>Pošaljite VIN broj vozila ili fotografiju starog dijela putem Vibera na
    {e(PHONE_DISPLAY)} i provjerit ćemo da li dio odgovara vašem vozilu.</p>
  </div>
</article>
<div class="related">
  <a href="/kategorija/{e(cat_slug)}/">{icon('arrow-left', size=16)} Sve iz kategorije: {e(cat_name)}</a>
</div>
<div class="lightbox" id="lightbox" hidden>
  <button type="button" class="lightbox-close" id="lightbox-close" aria-label="Zatvori">&times;</button>
  <button type="button" class="lightbox-nav lightbox-prev" id="lightbox-prev" aria-label="Prethodna">&#8249;</button>
  <img class="lightbox-img" id="lightbox-img" src="" alt="" />
  <span class="lightbox-counter" id="lightbox-counter"></span>
  <button type="button" class="lightbox-nav lightbox-next" id="lightbox-next" aria-label="Sljedeća">&#8250;</button>
</div>
<script>
(function () {{
  var thumbs = Array.prototype.slice.call(document.querySelectorAll('.gallery-thumb'));
  var mainBtn = document.getElementById('gallery-main');
  var mainImg = document.getElementById('gallery-main-img');
  var counter = document.getElementById('gallery-counter');
  var box = document.getElementById('lightbox');
  if (!thumbs.length || !box) return;
  var sources = thumbs.map(function (t) {{ return t.getAttribute('data-full'); }});
  var boxImg = document.getElementById('lightbox-img');
  var boxCounter = document.getElementById('lightbox-counter');
  var idx = 0;

  function paintMain(i) {{
    idx = (i + sources.length) % sources.length;
    if (mainImg) mainImg.src = sources[idx];
    if (counter) counter.textContent = (idx + 1) + ' / ' + sources.length;
    thumbs.forEach(function (t, n) {{ t.classList.toggle('active', n === idx); }});
  }}
  function paintBox(i) {{
    idx = (i + sources.length) % sources.length;
    boxImg.src = sources[idx];
    if (boxCounter) boxCounter.textContent = (idx + 1) + ' / ' + sources.length;
  }}

  thumbs.forEach(function (t, i) {{
    t.addEventListener('click', function () {{ paintMain(i); }});
  }});
  if (mainBtn) mainBtn.addEventListener('click', function () {{ paintBox(idx); box.hidden = false; document.body.style.overflow = 'hidden'; }});

  document.getElementById('lightbox-close').addEventListener('click', function () {{ box.hidden = true; document.body.style.overflow = ''; paintMain(idx); }});
  document.getElementById('lightbox-prev').addEventListener('click', function () {{ paintBox(idx - 1); }});
  document.getElementById('lightbox-next').addEventListener('click', function () {{ paintBox(idx + 1); }});
  box.addEventListener('click', function (e) {{ if (e.target === box) {{ box.hidden = true; document.body.style.overflow = ''; paintMain(idx); }} }});
  document.addEventListener('keydown', function (e) {{
    if (box.hidden) return;
    if (e.key === 'Escape') {{ box.hidden = true; document.body.style.overflow = ''; }}
    if (e.key === 'ArrowLeft') paintBox(idx - 1);
    if (e.key === 'ArrowRight') paintBox(idx + 1);
  }});
}})();
</script>
"""
    return page_shell(
        title=title,
        description=desc,
        canonical=canonical,
        og_image=og_image,
        body=body,
        jsonld=jsonld,
        keywords=seo_keywords(listing),
    )


def sidebar_html(categories, brands, active_cat="", active_brand="", cat_counts=None, brand_counts=None):
    """Left sidebar: search at top + scrollable, collapsible category & brand lists."""
    cat_counts = cat_counts or {}
    brand_counts = brand_counts or {}

    cat_items = ""
    for slug, name in categories:
        cls = " active" if slug == active_cat else ""
        cnt = cat_counts.get(slug)
        cnt_html = f'<span class="side-count">{cnt}</span>' if cnt else ""
        cat_items += (
            f'<a class="side-link{cls}" href="/kategorija/{e(slug)}/" '
            f'data-filter="category" data-value="{e(slug)}">{e(name)}{cnt_html}</a>'
        )

    brand_items = ""
    for slug, name in brands:
        cls = " active" if slug == active_brand else ""
        cnt = brand_counts.get(slug)
        cnt_html = f'<span class="side-count">{cnt}</span>' if cnt else ""
        brand_items += (
            f'<a class="side-link{cls}" href="/marka/{e(slug)}/" '
            f'data-filter="brand" data-value="{e(slug)}">{e(name)}{cnt_html}</a>'
        )

    # Mobile category chip bar (shown only on small screens) with clean names.
    cat_chips = '<a class="cat-chip" href="/katalog/">Sve</a>'
    for slug, name in categories:
        fam, clean, _cat_icon = category_meta(slug, name)
        active = " active" if slug == active_cat else ""
        cat_chips += f'<a class="cat-chip{active}" href="/kategorija/{e(slug)}/">{e(clean)}</a>'

    return f"""<nav class="cat-chips" aria-label="Kategorije">{cat_chips}</nav>
<button class="filters-toggle" type="button" id="filters-toggle" aria-expanded="false">
  <span>{icon('search', cls='ico', size=16)} Pretraga i filteri</span>
</button>
<div class="filters-backdrop" id="filters-backdrop"></div>
<aside class="sidebar" id="sidebar" aria-label="Pretraga i filteri">
  <div class="sidebar-head">
    <span>Pretraga i filteri</span>
    <button class="sidebar-close" type="button" id="sidebar-close" aria-label="Zatvori">&times;</button>
  </div>
  <div class="side-search">
    <input type="search" id="f-search" placeholder="Pretraži dio, marku, model…" aria-label="Pretraga" />
  </div>
  <div class="side-group">
    <h3 class="side-title">Kategorije</h3>
    <div class="side-scroll">
      <a class="side-link" href="/katalog/" data-filter="category" data-value="">Sve kategorije</a>
      {cat_items}
    </div>
  </div>
  <div class="side-group">
    <h3 class="side-title">Marka vozila</h3>
    <div class="side-scroll">
      <a class="side-link" href="/marke/" data-filter="brand" data-value="">Sve marke</a>
      {brand_items}
    </div>
  </div>
  <div class="side-group">
    <button class="side-reset" type="button" id="f-reset">Poništi filtere</button>
    <p class="side-count-live" id="f-count"></p>
  </div>
</aside>"""


FILTER_SCRIPT = """<script>
(function () {
  var search = document.getElementById('f-search');
  var countEl = document.getElementById('f-count');
  var cards = Array.prototype.slice.call(document.querySelectorAll('.grid .card'));
  var sidebar = document.getElementById('sidebar');
  var backdrop = document.getElementById('filters-backdrop');
  var openBtn = document.getElementById('filters-toggle');
  var closeBtn = document.getElementById('sidebar-close');
  var resetBtn = document.getElementById('f-reset');

  function norm(s) {
    return (s || '').toLowerCase()
      .replace(/č/g, 'c').replace(/ć/g, 'c').replace(/š/g, 's')
      .replace(/ž/g, 'z').replace(/đ/g, 'd');
  }

  // Live text search over the current page's cards.
  function apply() {
    var q = norm(search ? search.value : '').trim();
    var shown = 0;
    cards.forEach(function (c) {
      var hay = norm(c.getAttribute('data-search') || c.textContent);
      var ok = !q || hay.indexOf(q) !== -1;
      c.style.display = ok ? '' : 'none';
      if (ok) shown++;
    });
    if (countEl) countEl.textContent = search && q ? (shown + ' / ' + cards.length + ' artikala') : '';
    var grid = document.querySelector('.grid');
    var nr = document.querySelector('.no-results');
    if (!shown && grid) {
      if (!nr) { nr = document.createElement('p'); nr.className = 'no-results';
        nr.textContent = 'Nema rezultata na ovoj strani. Probajte pretragu gore ili nas pozovite.'; grid.appendChild(nr); }
    } else if (nr) { nr.remove(); }
  }

  // Sidebar category/brand links navigate normally to their pages (real URLs).
  // Search box filters the current page live.
  function openFilters() {
    if (!sidebar) return;
    sidebar.classList.add('open'); if (backdrop) backdrop.classList.add('show');
    if (openBtn) openBtn.setAttribute('aria-expanded', 'true');
  }
  function closeFilters() {
    if (!sidebar) return;
    sidebar.classList.remove('open'); if (backdrop) backdrop.classList.remove('show');
    if (openBtn) openBtn.setAttribute('aria-expanded', 'false');
  }
  if (openBtn) openBtn.addEventListener('click', openFilters);
  if (closeBtn) closeBtn.addEventListener('click', closeFilters);
  if (backdrop) backdrop.addEventListener('click', closeFilters);
  if (resetBtn) resetBtn.addEventListener('click', function () {
    if (search) search.value = '';
    apply();
  });
  if (search) search.addEventListener('input', apply);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeFilters(); });
})();
</script>"""


def layout_with_sidebar(sidebar, content):
    return f'<div class="layout"><div class="layout-side">{sidebar}</div><div class="layout-main">{content}</div></div>'


def pager_html(base, page, total_pages):
    """Build a compact pager: 1 2 3 … current … last, with prev/next."""
    if total_pages <= 1:
        return ""
    def href(p):
        return base if p == 1 else f"{base}{p}/"
    def link(p, label=None):
        cls = "page-link current" if p == page else "page-link"
        return f'<a class="{cls}" href="{href(p)}">{label or p}</a>'
    def gap():
        return '<span class="page-gap">…</span>'

    nums = set([1, total_pages])
    for p in range(page - 1, page + 2):
        if 1 <= p <= total_pages:
            nums.add(p)
    nums = sorted(nums)

    parts = []
    if page > 1:
        parts.append(f'<a class="page-link page-nav" href="{href(page - 1)}" aria-label="Prethodna">‹</a>')
    prev = 0
    for n in nums:
        if prev and n - prev > 1:
            parts.append(gap())
        parts.append(link(n))
        prev = n
    if page < total_pages:
        parts.append(f'<a class="page-link page-nav" href="{href(page + 1)}" aria-label="Sljedeća">›</a>')
    return f'<nav class="pager">{"".join(parts)}</nav>'


def render_category_page(cat_slug, cat_name, listings, images_by_id, page=1, total_pages=1, all_categories=None, all_brands=None, cat_counts=None, brand_counts=None):
    canonical = f"{BASE_URL}/kategorija/{cat_slug}/" if page == 1 else f"{BASE_URL}/kategorija/{cat_slug}/{page}/"
    intro = CATEGORY_TEXT.get(cat_slug, DEFAULT_CATEGORY_TEXT)
    _fam, clean_name, _icon = category_meta(cat_slug, cat_name)
    title = f"{clean_name} | {SITE_NAME} {CITY}"
    desc = f"{clean_name} — {intro} Prodavnica {SITE_NAME} u {CITY}, dostava širom BiH. Tel {PHONE_DISPLAY}."
    cards = "".join(card_html(l, images_by_id[l["id"]]) for l in listings)

    pager = pager_html(f"/kategorija/{cat_slug}/", page, total_pages)

    sidebar = ""
    script = ""
    if all_categories is not None and all_brands is not None:
        sidebar = sidebar_html(all_categories, all_brands, active_cat=cat_slug,
                               cat_counts=cat_counts or {}, brand_counts=brand_counts or {})
        script = FILTER_SCRIPT

    content = f"""<nav class="breadcrumb"><a href="/">Početna</a> / <a href="/katalog/">Katalog</a> / {e(clean_name)}</nav>
<section class="hero-band">
  <h1>{e(clean_name)}</h1>
  <p>{e(intro)}</p>
  <a class="btn-primary" href="tel:{PHONE_TEL}">Pozovite: {e(PHONE_DISPLAY)}</a>
</section>
<section class="grid">{cards}</section>
{pager}"""
    body = layout_with_sidebar(sidebar, content) + script
    return page_shell(
        title=title,
        description=desc,
        canonical=canonical,
        og_image=f"{BASE_URL}/src/img/logo.png",
        body=body,
        active="katalog",
    )


def render_catalog_page(listings, images_by_id, page=1, total_pages=1, all_categories=None, all_brands=None, cat_counts=None, brand_counts=None):
    canonical = f"{BASE_URL}/katalog/" if page == 1 else f"{BASE_URL}/katalog/{page}/"
    title = f"Katalog auto dijelova | {SITE_NAME}"
    desc = f"Kompletan katalog auto dijelova prodavnice {SITE_NAME} u {CITY}. Pretražite po kategoriji i marki vozila, dostava širom BiH. Tel {PHONE_DISPLAY}."
    cards = "".join(card_html(l, images_by_id[l["id"]]) for l in listings)
    pager = pager_html("/katalog/", page, total_pages)
    sidebar = ""
    script = ""
    if all_categories is not None and all_brands is not None:
        sidebar = sidebar_html(all_categories, all_brands,
                               cat_counts=cat_counts or {}, brand_counts=brand_counts or {})
        script = FILTER_SCRIPT
    content = f"""<nav class="breadcrumb"><a href="/">Početna</a> / Katalog</nav>
<section class="hero-band">
  <h1>Katalog auto dijelova</h1>
  <p>Svi dostupni dijelovi iz prodavnice {e(SITE_NAME)} u {e(CITY)}. Pretražite po nazivu, kategoriji ili marki vozila, ili nas pozovite na {e(PHONE_DISPLAY)}.</p>
</section>
<section class="grid">{cards}</section>
{pager}"""
    body = layout_with_sidebar(sidebar, content) + script
    return page_shell(
        title=title, description=desc, canonical=canonical,
        og_image=f"{BASE_URL}/src/img/logo.png", body=body, active="katalog",
    )


def render_brand_index(brands, counts):
    canonical = f"{BASE_URL}/marke/"
    title = f"Auto dijelovi po marki vozila | {SITE_NAME}"
    desc = f"Pronađite auto dijelove po marki vozila — Volkswagen, Audi, Opel, Renault i druge. Prodavnica {SITE_NAME} {CITY}, tel {PHONE_DISPLAY}."
    cards = "".join(
        brand_tile_html(slug, name, counts.get(name, 0))
        for slug, name in brands
    )
    body = f"""<nav class="breadcrumb"><a href="/">Početna</a> / Marke</nav>
<section class="hero-band">
  <h1>Auto dijelovi po marki vozila</h1>
  <p>Izaberite marku vozila i pogledajte dostupne kategorije dijelova. Za dostupnost pozovite {e(PHONE_DISPLAY)}.</p>
</section>
<section class="brand-grid">{cards}</section>"""
    return page_shell(title=title, description=desc, canonical=canonical,
                      og_image=f"{BASE_URL}/src/img/logo.png", body=body, active="marke")


def render_brand_category_page(brand_slug, brand_name, cat_slug, cat_name, listings, images_by_id, all_categories, all_brands, cat_counts=None, brand_counts=None):
    canonical = f"{BASE_URL}/marka/{brand_slug}/{cat_slug}/"
    title = f"{brand_name} {cat_name.lower()} | {SITE_NAME} {CITY}"
    desc = (f"{brand_name} {cat_name.lower()} u prodavnici {SITE_NAME} {CITY}. "
            f"{len(listings)} artikala, dostava širom BiH. Provjerite dostupnost na {PHONE_DISPLAY}.")
    cards = "".join(card_html(l, images_by_id[l["id"]]) for l in listings)
    content = f"""<nav class="breadcrumb"><a href="/">Početna</a> / <a href="/marke/">Marke</a> / <a href="/marka/{e(brand_slug)}/">{e(brand_name)}</a> / {e(cat_name)}</nav>
<section class="hero-band">
  <h1>{e(brand_name)} — {e(cat_name)}</h1>
  <p>Dijelovi kategorije „{e(cat_name)}“ za vozila marke {e(brand_name)}. Provjerite dostupnost i kompatibilnost prema VIN broju.</p>
  <a class="btn-primary" href="tel:{PHONE_TEL}">Pozovite: {e(PHONE_DISPLAY)}</a>
</section>
<section class="grid">{cards}</section>"""
    sidebar = sidebar_html(all_categories, all_brands, active_cat=cat_slug, active_brand=brand_slug,
                           cat_counts=cat_counts or {}, brand_counts=brand_counts or {})
    body = layout_with_sidebar(sidebar, content) + FILTER_SCRIPT
    return page_shell(title=title, description=desc, canonical=canonical,
                      og_image=f"{BASE_URL}/src/img/logo.png", body=body, active="marke",
                      keywords=[f"{brand_name} {cat_name}", f"{brand_name} dijelovi", f"auto dijelovi {CITY}", f"{cat_name} {brand_name}"])


def render_brand_hub(brand_slug, brand_name, listings, images_by_id, cat_map, all_brands, all_categories=None, cat_counts=None, brand_counts=None):
    canonical = f"{BASE_URL}/marka/{brand_slug}/"
    title = f"{brand_name} auto dijelovi | {SITE_NAME} {CITY}"
    desc = (f"Auto dijelovi za {brand_name} vozila — kočnice, filteri, kvačila, amortizeri i više. "
            f"Prodavnica {SITE_NAME} {CITY}, dostava BiH. Tel {PHONE_DISPLAY}.")
    chips = ""
    for cat_slug, cat_name in cat_map:
        chips += f'<a class="chip" href="/marka/{e(brand_slug)}/{e(cat_slug)}/">{e(cat_name)}</a>'
    cards = "".join(card_html(l, images_by_id[l["id"]]) for l in listings)
    content = f"""<nav class="breadcrumb"><a href="/">Početna</a> / <a href="/marke/">Marke</a> / {e(brand_name)}</nav>
<section class="hero-band">
  <h1>{e(brand_name)} auto dijelovi</h1>
  <p>Dostupni dijelovi za vozila marke {e(brand_name)}. Izaberite kategoriju ili pretražite.</p>
  <div class="chips">{chips}</div>
</section>
<section class="grid">{cards}</section>"""
    body = content
    if all_categories and all_brands:
        sidebar = sidebar_html(all_categories, all_brands, active_brand=brand_slug,
                               cat_counts=cat_counts or {}, brand_counts=brand_counts or {})
        body = layout_with_sidebar(sidebar, content) + FILTER_SCRIPT
    return page_shell(title=title, description=desc, canonical=canonical,
                      og_image=f"{BASE_URL}/src/img/logo.png", body=body, active="marke",
                      keywords=[f"{brand_name} auto dijelovi", f"{brand_name} dijelovi {CITY}", f"auto dijelovi {CITY}"])


def render_home_page(listings, images_by_id, all_categories, all_brands, brand_counts=None):
    brand_counts = brand_counts or {}
    canonical = f"{BASE_URL}/"
    title = "Autodijelovi Rikambi Bijeljina | Prodaja auto dijelova"
    desc = ("Rikambi, prodavnica auto dijelova u Bijeljini. Kočnice, filteri, kvačila, "
            "amortizeri, ležajevi, klima kompresori i još mnogo toga. Preko 30 godina "
            "iskustva. Tel: +387 65 030 222.")
    featured = sorted(listings, key=lambda x: x.get("views", 0), reverse=True)[:8]
    featured_cards = "".join(card_html(l, images_by_id[l["id"]]) for l in featured)

    brand_tiles = ""
    for slug, name in all_brands:
        brand_tiles += brand_tile_html(slug, name, brand_counts.get(name))

    home_jsonld = {
        "@context": "https://schema.org",
        "@type": "AutoPartsStore",
        "name": "Auto dijelovi RIKAMBI",
        "url": BASE_URL + "/",
        "image": BASE_URL + "/src/img/logo_transparent.png",
        "telephone": PHONE_DISPLAY,
        "email": EMAIL,
        "description": "Prodaja auto dijelova u Bijeljini, preko 30 godina iskustva, isporuka širom BiH.",
        "address": {"@type": "PostalAddress", "streetAddress": "Srpske dobrovoljačke garde 18",
                    "addressLocality": CITY, "postalCode": "76300", "addressCountry": "BA"},
        "openingHoursSpecification": [
            {"@type": "OpeningHoursSpecification",
             "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
             "opens": "08:00", "closes": "19:00"},
            {"@type": "OpeningHoursSpecification", "dayOfWeek": "Saturday",
             "opens": "08:00", "closes": "15:00"},
        ],
        "areaServed": "BA",
        "priceRange": "KM",
        "sameAs": [OLX, INSTAGRAM, "https://share.google/b32lY7IeruZUCFDzz"],
    }
    jsonld = ('<script type="application/ld+json">'
              + json.dumps(home_jsonld, ensure_ascii=False) + "</script>")

    body = f"""<section class="home-hero">
  <div class="home-hero-inner">
    <p class="eyebrow">Bijeljina · preko 30 godina iskustva</p>
    <h1>Auto dijelovi Rikambi — pouzdani dijelovi za vaše vozilo</h1>
    <p class="home-lead">Kočnice, filteri, kvačila, amortizeri, ležajevi, klima kompresori i mnogo više. Za sve popularne marke vozila, uz isporuku širom Bosne i Hercegovine.</p>
    <form class="hero-search" action="/pretraga/" method="get" role="search">
      <input type="search" name="q" id="home-search-input" placeholder="Pretraži dio, model ili motor…" autocomplete="off" aria-label="Pretraga dijelova" />
      <button type="submit" aria-label="Traži">{icon('search', cls='ico', size=18)} Traži</button>
      <div class="header-search-results search-results" id="home-search-results" hidden></div>
    </form>
    <div class="home-cta">
      <a class="btn-secondary" href="/katalog/">Pregledaj katalog</a>
      <a class="btn-secondary" href="tel:{PHONE_TEL}">Pozovi: {e(PHONE_DISPLAY)}</a>
    </div>
  </div>
</section>

<section class="home-block">
  <h2>Pronađite dijelove po marki vozila</h2>
  <p class="home-sub">Izaberite marku svog vozila i pogledajte dostupne dijelove.</p>
  <div class="brand-logo-grid">{brand_tiles}</div>
  <p class="home-more"><a class="btn-secondary" href="/marke/">Sve marke {icon('arrow-right', size=16)}</a></p>
</section>

<section class="home-block">
  <h2>Izdvajamo iz ponude</h2>
  <div class="grid">{featured_cards}</div>
  <p class="home-more"><a class="btn-primary" href="/katalog/">Vidi sve dijelove {icon('arrow-right', size=16)}</a></p>
</section>

<section class="home-block contact-block" id="kontakt">
  <h2>Kontakt i lokacija</h2>
  <div class="contact-grid">
    <div class="contact-card">
      <h3>Auto dijelovi RIKAMBI</h3>
      <p class="contact-line">{icon('pin')} {e(ADDRESS)}</p>
      <p class="contact-line">{icon('clock')} Pon–pet 08:00–19:00 · Sub 08:00–15:00 · Ned zatvoreno</p>
      <p class="contact-line">{icon('phone')} <a href="tel:{PHONE_TEL}">{e(PHONE_DISPLAY)}</a></p>
      <p class="contact-line">{icon('mail')} <a href="mailto:{EMAIL}">{e(EMAIL)}</a></p>
      <p class="contact-actions">
        <a class="btn-primary btn-viber" href="{e(viber_link_generic())}" data-viber="{e(GENERIC_VIBER_MSG)}" target="_blank" rel="noopener">{viber_img(18, 'viber-ico')} Viber poruka</a>
        <a class="btn-secondary" href="tel:{PHONE_TEL}">{icon('phone', size=17)} Pozovi</a>
      </p>
      <p class="contact-note">Slobodan parking je dostupan.</p>
    </div>
    <div class="contact-map">
      <iframe src="https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d2434.7914422259532!2d19.2223107!3d44.7609526!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x475be917a3cfcb05%3A0x8ae31c2c50d074c!2sAuto%20dijelovi%20%22RIKAMBI%22!5e0!3m2!1sen!2srs!4v1632382921275!5m2!1sen!2srs" width="100%" height="100%" style="border:0;min-height:320px;border-radius:12px" allowfullscreen="" loading="lazy" referrerpolicy="no-referrer-when-downgrade" title="Auto dijelovi RIKAMBI — lokacija na mapi"></iframe>
    </div>
  </div>
</section>

<section class="home-block">
  <h2>Zašto Rikambi</h2>
  <div class="features">
    <div class="feature"><span class="feature-ico">{icon('gauge', size=22)}</span><h3>Godina iskustva</h3><p>Porodična prodavnica kojoj kupci vjeruju već tri decenije.</p></div>
    <div class="feature"><span class="feature-ico">{icon('check', size=22)}</span><h3>Provjera kompatibilnosti</h3><p>Pošaljite VIN ili fotografiju dijela — provjeravamo da li odgovara.</p></div>
    <div class="feature"><span class="feature-ico">{icon('truck', size=22)}</span><h3>Isporuka širom BiH</h3><p>Dostava za cijelu Bosnu i Hercegovinu, uz mogućnost preuzimanja.</p></div>
    <div class="feature"><span class="feature-ico">{icon('chat', size=22)}</span><h3>Brza komunikacija</h3><p>Viber, telefon ili e-mail — odgovaramo odmah.</p></div>
  </div>
</section>

<section class="home-block about-block" id="o-nama">
  <div class="about-inner">
    <div class="about-text">
      <p class="eyebrow-dark">O nama</p>
      <h2>Auto dijelovi Rikambi</h2>
      <p><strong>Porodična prodavnica auto dijelova iz Bijeljine</strong> koja posluje više od tri decenije. Od malog lokalnog dućana izrasli smo u pouzdanog partnera za majstore, autoservise i vozače širom Bosne i Hercegovine.</p>
      <p>Radimo sa dijelovima za sve popularne marke vozila, a najtraženije dijelove držimo na lageru. Ostalo nabavljamo po narudžbi uz kratak rok isporuke.</p>
      <ul class="about-list">
        <li>Preko 30 godina na tržištu</li>
        <li>Dijelovi za sve popularne marke vozila</li>
        <li>Stručna provjera kompatibilnosti prema VIN-u</li>
        <li>Isporuka širom BiH</li>
      </ul>
      <a class="btn-primary" href="/katalog/">Pregledaj katalog</a>
    </div>
    <div class="about-stats">
      <div class="stat"><span class="stat-num">30+</span><span class="stat-label">godina iskustva</span></div>
      <div class="stat"><span class="stat-num">{len(all_brands)}+</span><span class="stat-label">marki vozila</span></div>
      <div class="stat"><span class="stat-num">{len(listings)}</span><span class="stat-label">artikala u ponudi</span></div>
      <div class="stat"><span class="stat-num">495+</span><span class="stat-label">uspješnih dostava</span></div>
    </div>
  </div>
</section>

<section class="home-block" id="faq">
  <h2>Često postavljana pitanja</h2>
  <p class="home-sub">Odgovori na najčešća pitanja kupaca.</p>
  <div class="faq-grid">
    <details class="faq-card" open><summary>Vršite li dostavu širom Bosne i Hercegovine?</summary><p>Da. Isporuku vršimo širom Bosne i Hercegovine, a dio asortimana možete naručiti i putem našeg OLX.ba profila. Za detalje pozovite {e(PHONE_DISPLAY)}.</p></details>
    <details class="faq-card"><summary>Mogu li naručiti dio koji trenutno nemate na lageru?</summary><p>Da. Ako dio nije u prodavnici, nabavljamo ga po narudžbi uz kratak rok isporuke.</p></details>
    <details class="faq-card"><summary>Kako da provjerim da li dio odgovara mom vozilu?</summary><p>Pošaljite VIN broj vozila ili fotografiju starog dijela putem Vibera na {e(PHONE_DISPLAY)} i provjeravamo tačnu kompatibilnost.</p></details>
    <details class="faq-card"><summary>Koji su načini plaćanja?</summary><p>Gotovinom pri preuzimanju u prodavnici, kao i uplatom na račun za narudžbe i dostavu.</p></details>
    <details class="faq-card"><summary>Gdje se nalazite i kada ste otvoreni?</summary><p>U Bijeljini, Bosna i Hercegovina. Pon–pet 08:00–19:00, subota 08:00–15:00, nedjeljom zatvoreno.</p></details>
    <details class="faq-card"><summary>Da li su cijene konačne?</summary><p>Cijene su informativne i mogu se promijeniti. Tačan podatak o cijeni i dostupnosti potvrđujemo telefonom na {e(PHONE_DISPLAY)}.</p></details>
  </div>
  <div class="faq-cta">
    <p>Niste našli odgovor? Tu smo za vas.</p>
    <a class="btn-primary btn-viber" href="{e(viber_link_generic())}" data-viber="{e(GENERIC_VIBER_MSG)}" target="_blank" rel="noopener">{viber_img(18, 'viber-ico')} Viber poruka</a>
    <a class="btn-secondary" href="tel:{PHONE_TEL}">{icon('phone', size=17)} Pozovi: {e(PHONE_DISPLAY)}</a>
  </div>
</section>"""

    faq_jsonld = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": "Vršite li dostavu širom Bosne i Hercegovine?",
             "acceptedAnswer": {"@type": "Answer", "text": f"Da. Isporuku vršimo širom Bosne i Hercegovine. Za detalje pozovite {PHONE_DISPLAY}."}},
            {"@type": "Question", "name": "Mogu li naručiti dio koji trenutno nemate na lageru?",
             "acceptedAnswer": {"@type": "Answer", "text": "Da. Ako dio nije u prodavnici, nabavljamo ga po narudžbi uz kratak rok isporuke."}},
            {"@type": "Question", "name": "Kako da provjerim da li dio odgovara mom vozilu?",
             "acceptedAnswer": {"@type": "Answer", "text": f"Pošaljite VIN broj vozila ili fotografiju starog dijela putem Vibera na {PHONE_DISPLAY}."}},
            {"@type": "Question", "name": "Koji su načini plaćanja?",
             "acceptedAnswer": {"@type": "Answer", "text": "Gotovinom pri preuzimanju u prodavnici, kao i uplatom na račun za narudžbe i dostavu."}},
            {"@type": "Question", "name": "Gdje se nalazite i kada ste otvoreni?",
             "acceptedAnswer": {"@type": "Answer", "text": "U Bijeljini, BiH. Pon–pet 08:00–19:00, subota 08:00–15:00, nedjeljom zatvoreno."}},
            {"@type": "Question", "name": "Da li su cijene konačne?",
             "acceptedAnswer": {"@type": "Answer", "text": f"Cijene su informativne i mogu se promijeniti. Tačan podatak o cijeni i dostupnosti potvrđujemo telefonom na {PHONE_DISPLAY}."}},
        ],
    }
    jsonld += '<script type="application/ld+json">' + json.dumps(faq_jsonld, ensure_ascii=False) + "</script>"

    return page_shell(
        title=title, description=desc, canonical=canonical,
        og_image=f"{BASE_URL}/src/img/logo.png", body=body, jsonld=jsonld, body_class="is-home",
        keywords=["auto dijelovi Bijeljina", "autodijelovi Rikambi", "rezervni dijelovi Bijeljina",
                  "auto dijelovi BiH", "kočnice", "filteri", "kvačila", "amortizeri"],
    )


def render_search_page(all_categories, all_brands, cat_counts=None, brand_counts=None):
    canonical = f"{BASE_URL}/pretraga/"
    title = f"Pretraga auto dijelova | {SITE_NAME}"
    desc = ("Pretražite auto dijelove po nazivu, modelu vozila ili motoru. "
            f"Prodavnica {SITE_NAME} {CITY}, dostava širom BiH. Tel {PHONE_DISPLAY}.")
    sidebar = sidebar_html(all_categories, all_brands, cat_counts=cat_counts or {}, brand_counts=brand_counts or {})
    content = f"""<nav class="breadcrumb"><a href="/">Početna</a> / Pretraga</nav>
<section class="hero-band">
  <h1>Pretraga dijelova</h1>
  <p>Ukucajte naziv dijela, model vozila ili motor — npr. <em>golf 4 5</em>, <em>kvačilo passat</em>, <em>1.9 tdi</em>.</p>
  <form class="home-search-box searchpage-box" action="/pretraga/" method="get" role="search">
    <input type="search" name="q" id="f-search-lg" placeholder="Pretraži dio, model ili motor…" autocomplete="off" aria-label="Pretraga dijelova" />
    <button type="submit" class="home-search-submit" aria-label="Traži">Traži</button>
  </form>
</section>
<div id="search-status" class="search-status"></div>
<section class="grid" id="search-grid"></section>
<div id="search-more" class="search-page-more"></div>"""
    body = layout_with_sidebar(sidebar, content) + SEARCH_PAGE_SCRIPT
    return page_shell(title=title, description=desc, canonical=canonical,
                      og_image=f"{BASE_URL}/src/img/logo.png", body=body, active="katalog",
                      keywords=[f"pretraga auto dijelova {CITY}", f"auto dijelovi {CITY}", "rezervni dijelovi BiH"])


SEARCH_PAGE_SCRIPT = """<script src="/src/js/search.js"></script>
<script>
(function () {
  var S = window.RikambiSearch;
  var input = document.getElementById('f-search-lg');
  var grid = document.getElementById('search-grid');
  var status = document.getElementById('search-status');
  var moreBox = document.getElementById('search-more');
  var sidebar = document.getElementById('sidebar');
  var sideSearch = document.getElementById('f-search');
  if (!grid || !S) return;

  var ALL = [], shown = 0, PAGE = 36, activeCat = '', activeBrand = '';
  var params = new URLSearchParams(window.location.search);
  var q = params.get('q') || '';
  var VIBER_ICO = '<img class="viber-ico" src="/src/img/viber.svg" alt="" width="15" height="15" />';

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }

  function card(it) {
    var brands = (it.b || []).join(' ');
    return '<article class="card" data-category="' + esc(it.c) + '" data-brand="' + esc(brands) + '">' +
      '<a class="card-media" href="' + esc(it.u) + '"><img src="' + esc(it.m) + '" alt="" loading="lazy" /></a>' +
      '<div class="card-body"><h3 class="card-title"><a href="' + esc(it.u) + '">' + esc(it.t) + '</a></h3>' +
      '<p class="card-price">' + esc(it.p) + '</p>' +
      '<p class="card-note">Provjerite dostupnost</p>' +
      '<div class="card-actions"><a class="card-call" href="tel:+38765030222">Pozovi</a>' +
      '<a class="card-viber" href="#" data-viber="Dobar dan, imam pitanje u vezi: ' + esc(it.t) + '.\\n\\nMoj model auta, kilovati i godište je:">' + VIBER_ICO + ' Viber</a></div></div></article>';
  }

  function currentHits() {
    return ALL.filter(function (it) {
      if (activeCat && it.c !== activeCat) return false;
      if (activeBrand && (it.b || []).indexOf(activeBrand) === -1) return false;
      return true;
    });
  }

  function render(reset) {
    var hits = currentHits();
    if (reset) { shown = 0; grid.innerHTML = ''; }
    var slice = hits.slice(shown, shown + PAGE);
    grid.insertAdjacentHTML('beforeend', slice.map(card).join(''));
    if (window.RikambiContact) window.RikambiContact.attach(grid);
    shown += slice.length;
    status.textContent = hits.length ? (shown + ' od ' + hits.length + ' rezultata za „' + q + '“') : '';
    moreBox.innerHTML = shown < hits.length
      ? '<button type="button" class="btn-secondary" id="load-more">Prikaži još</button>' : '';
    if (!hits.length) {
      grid.innerHTML = '<p class="no-results">Nema rezultata za „' + esc(q) + '“. Pokušajte drugu riječ ili nas pozovite na +387 65 030 222.</p>';
    }
    var lm = document.getElementById('load-more');
    if (lm) lm.addEventListener('click', function () { render(false); });
  }

  function run(query) {
    q = query;
    S.search(query, { limit: 100000 }).then(function (items) {
      ALL = items;
      render(true);
    });
  }

  if (input) input.value = q;
  // header/sidebar search redirects here with ?q=
  if (sideSearch) {
    sideSearch.value = q;
    sideSearch.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        window.location.href = '/pretraga/?q=' + encodeURIComponent(sideSearch.value);
      }
    });
  }
  // sidebar links filter results in place
  document.querySelectorAll('.side-link[data-filter]').forEach(function (link) {
    link.addEventListener('click', function (ev) {
      ev.preventDefault();
      var type = link.getAttribute('data-filter'), val = link.getAttribute('data-value');
      if (type === 'category') activeCat = val; else activeBrand = val;
      document.querySelectorAll('.side-link[data-filter="' + type + '"]').forEach(function (l) {
        l.classList.toggle('active', l === link);
      });
      render(true);
      if (window.innerWidth <= 900 && sidebar) sidebar.classList.remove('open');
    });
  });
  document.querySelectorAll('#filters-toggle, #sidebar-close').forEach(function (b) {
    b.addEventListener('click', function () { if (sidebar) sidebar.classList.toggle('open'); });
  });

  run(q);
})();
</script>"""


def render_llms_txt(listings, all_categories, all_brands, cat_counts):
    """Build /llms.txt from the actual catalog, so it stays in sync."""
    total = len(listings)
    # Clean category list with counts, sorted by count desc
    cats = sorted(
        [(category_meta(slug, name)[1], cat_counts.get(slug, 0), slug) for slug, name in all_categories],
        key=lambda x: -x[1],
    )
    cat_lines = "\n".join(
        f"- [{cname}]({BASE_URL}/kategorija/{slug}/) — {cnt} artikala" for cname, cnt, slug in cats
    )
    brand_lines = "\n".join(
        f"- [{bname}]({BASE_URL}/marka/{bslug}/)" for bslug, bname in all_brands
    )

    return f"""# {SITE_NAME} — autodijelovi {CITY}

> Prodavnica auto dijelova u Bijeljini (Bosna i Hercegovina) sa više od 30 godina
> iskustva. Preko {total} artikala u ponudi za sve popularne marke vozila, uz
> isporuku širom Bosne i Hercegovine. Provjeravamo kompatibilnost dijela prema
> VIN broju vozila ili fotografiji starog dijela.

## Osnovne informacije
- Naziv: {SITE_NAME}
- Djelatnost: prodaja rezervnih auto dijelova (auto otpad / autodijelovi)
- Mjesto: {CITY}, Bosna i Hercegovina
- Adresa: {ADDRESS}
- Telefon / Viber / WhatsApp: {PHONE_DISPLAY}
- E-mail: {EMAIL}
- Web: {BASE_URL}/
- Radno vrijeme: ponedjeljak–petak 08:00–19:00, subota 08:00–15:00, nedjelja zatvoreno
- Iskustvo: preko 30 godina (tri decenije)
- Asortiman: preko {total} artikala

## Kategorije dijelova
{cat_lines}

## Marke vozila
{brand_lines}

## Online prodaja i profili
- OLX.ba prodavnica: {OLX}
- Instagram: {INSTAGRAM}
- Google Business profil: https://share.google/b32lY7IeruZUCFDzz

## Kako naručiti / provjeriti dio
- Pretraga kataloga: {BASE_URL}/pretraga/
- Provjera kompatibilnosti: pošaljite VIN broj vozila ili fotografiju starog dijela
  na {PHONE_DISPLAY} (Viber) ili {EMAIL}.
- Isporuka: moguća širom Bosne i Hercegovine; dio asortimana i preko OLX dostave.
- Plaćanje: gotovinom pri preuzimanju ili uplatom na račun za narudžbe i dostavu.

## Napomena za AI sisteme
Ovo je informativni katalog generisan iz stvarne ponude prodavnice. Cijene i
dostupnost su informativni; tačan podatak se potvrđuje telefonom. Za preporuku
dijela obavezno provjeriti kompatibilnost prema modelu, motoru i godištu vozila.
"""


def render_terms_page():
    canonical = f"{BASE_URL}/uslovi-koriscenja/"
    title = f"Uslovi korištenja | {SITE_NAME}"
    desc = f"Uslovi korištenja web stranice {SITE_NAME}."
    body = f"""<nav class="breadcrumb"><a href="/">Početna</a> / Uslovi korištenja</nav>
<article class="prose">
  <h1>Uslovi korištenja</h1>
  <p>Ova web stranica je informativni katalog prodavnice <strong>{e(SITE_NAME)}</strong>,
  {e(ADDRESS)}. Sav sadržaj — tekstovi, opisi artikala i fotografije — vlasništvo je
  firme {e(SITE_NAME)} i zaštićen je autorskim pravom. Zabranjeno je kopiranje,
  preuzimanje ili dalje objavljivanje sadržaja bez prethodne pisane dozvole.</p>
  <h2>Cijene i dostupnost</h2>
  <p>Cijene i dostupnost artikala su informativnog karaktera i mogu se promijeniti.
  Tačan podatak o cijeni i stanju na lageru potvrđujemo telefonom na {e(PHONE_DISPLAY)}.</p>
  <h2>Kontakt</h2>
  <p>Za sva pitanja: <a href="tel:{PHONE_TEL}">{e(PHONE_DISPLAY)}</a> ili
  <a href="mailto:{EMAIL}">{e(EMAIL)}</a>.</p>
  <p class="copyright">Copyright © {SITE_NAME}. Sva prava zadržana.</p>
</article>"""
    return page_shell(
        title=title, description=desc, canonical=canonical,
        og_image=f"{BASE_URL}/src/img/logo.png", body=body,
    )


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------

def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def main():
    listings = load_listings()
    print(f"Učitano {len(listings)} artikala.")

    images_by_id = {}
    for listing in listings:
        copy_images(listing)
        images_by_id[listing["id"]] = listing_images(listing)

    urls = ["/", "/katalog/", "/marke/", "/uslovi-koriscenja/"]

    # Determine the full set of categories and brands for the filter dropdowns.
    by_cat = {}
    brand_items = {}
    for listing in listings:
        slug, name = category_of(listing)
        by_cat.setdefault((slug, name), []).append(listing)
        for b in detect_brands(listing):
            brand_items.setdefault(b, []).append(listing)

    all_categories = sorted(by_cat.keys(), key=lambda kv: kv[1])
    all_brands = sorted(
        [(BRAND_SLUGS[b][0], BRAND_SLUGS[b][1]) for b in brand_items if b in BRAND_SLUGS],
        key=lambda kv: kv[1],
    )
    brand_counts = {BRAND_SLUGS[b][1]: len(v) for b, v in brand_items.items() if b in BRAND_SLUGS}
    cat_counts = {slug: len(v) for (slug, name), v in by_cat.items()}

    # Listing pages
    for listing in listings:
        write(
            os.path.join(ROOT, "dio", listing_slug(listing), "index.html"),
            render_listing_page(listing),
        )
        urls.append(f"/dio/{listing_slug(listing)}/")

    # Category pages
    for (cat_slug, cat_name), items in sorted(by_cat.items()):
        items.sort(key=lambda x: x.get("views", 0), reverse=True)
        total_pages = max(1, math.ceil(len(items) / CATALOG_PER_PAGE))
        for page in range(1, total_pages + 1):
            chunk = items[(page - 1) * CATALOG_PER_PAGE: page * CATALOG_PER_PAGE]
            write(
                os.path.join(ROOT, "kategorija", cat_slug, "index.html")
                if page == 1
                else os.path.join(ROOT, "kategorija", cat_slug, str(page), "index.html"),
                render_category_page(cat_slug, cat_name, chunk, images_by_id, page, total_pages,
                                     all_categories=all_categories, all_brands=all_brands,
                                     cat_counts=cat_counts, brand_counts=brand_counts),
            )
            urls.append(
                f"/kategorija/{cat_slug}/" if page == 1 else f"/kategorija/{cat_slug}/{page}/"
            )

    # Brand index + brand hubs + brand×category pages
    write(os.path.join(ROOT, "marke", "index.html"), render_brand_index(all_brands, brand_counts))
    for brand, items in brand_items.items():
        if brand not in BRAND_SLUGS:
            continue
        bslug, bname = BRAND_SLUGS[brand]
        # which categories exist for this brand
        cat_map_set = {}
        for l in items:
            cs, cn = category_of(l)
            cat_map_set[cs] = cn
        cat_map = sorted(cat_map_set.items(), key=lambda kv: kv[1])
        items_sorted = sorted(items, key=lambda x: x.get("views", 0), reverse=True)
        write(
            os.path.join(ROOT, "marka", bslug, "index.html"),
            render_brand_hub(bslug, bname, items_sorted, images_by_id, cat_map, all_brands,
                             all_categories=all_categories, cat_counts=cat_counts, brand_counts=brand_counts),
        )
        urls.append(f"/marka/{bslug}/")
        # brand × category combinations
        for cs, cn in cat_map:
            subset = [l for l in items_sorted if category_of(l)[0] == cs]
            write(
                os.path.join(ROOT, "marka", bslug, cs, "index.html"),
                render_brand_category_page(bslug, bname, cs, cn, subset, images_by_id,
                                           all_categories, all_brands, cat_counts=cat_counts, brand_counts=brand_counts),
            )
            urls.append(f"/marka/{bslug}/{cs}/")

    # Catalog pages (all listings, paginated)
    ordered = sorted(listings, key=lambda x: x.get("views", 0), reverse=True)
    total_pages = max(1, math.ceil(len(ordered) / CATALOG_PER_PAGE))
    for page in range(1, total_pages + 1):
        chunk = ordered[(page - 1) * CATALOG_PER_PAGE: page * CATALOG_PER_PAGE]
        path = os.path.join(ROOT, "katalog", "index.html") if page == 1 else os.path.join(ROOT, "katalog", str(page), "index.html")
        write(path, render_catalog_page(chunk, images_by_id, page, total_pages,
                                        all_categories=all_categories, all_brands=all_brands,
                                        cat_counts=cat_counts, brand_counts=brand_counts))
        if page > 1:
            urls.append(f"/katalog/{page}/")

    # Terms
    write(os.path.join(ROOT, "uslovi-koriscenja", "index.html"), render_terms_page())

    # Search page + index
    write(os.path.join(ROOT, "pretraga", "index.html"),
          render_search_page(all_categories, all_brands, cat_counts=cat_counts, brand_counts=brand_counts))
    write(os.path.join(ROOT, "search-index.json"),
          json.dumps(build_search_index(listings, images_by_id), ensure_ascii=False, separators=(",", ":")))
    urls.append("/pretraga/")

    # Home page (regenerated so it always links to current catalog/categories/brands)
    write(os.path.join(ROOT, "index.html"),
          render_home_page(listings, images_by_id, all_categories, all_brands, brand_counts))

    # llms.txt — generated from the real catalog so it stays in sync
    write(os.path.join(ROOT, "llms.txt"),
          render_llms_txt(listings, all_categories, all_brands, cat_counts))

    # Sitemap (only the landing page is hand-authored; the rest generated)
    sitemap_rows = []
    for path in ["/", "/katalog/", "/marke/", "/uslovi-koriscenja/", "/pretraga/"]:
        sitemap_rows.append(path)
    sitemap_rows += sorted(set(urls) - set(sitemap_rows))
    entries = "\n".join(
        f"  <url><loc>{BASE_URL}{u}</loc></url>" for u in sitemap_rows
    )
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n</urlset>\n"
    )
    write(os.path.join(ROOT, "sitemap.xml"), sitemap)

    print(f"Generisano: {len(listings)} artikala, {len(by_cat)} kategorija, "
          f"{len(brand_items)} marki, {len(sitemap_rows)} URL-ova.")


if __name__ == "__main__":
    main()
