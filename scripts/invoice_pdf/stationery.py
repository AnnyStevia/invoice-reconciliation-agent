"""Fictional letterhead. It contains no amounts, products, or tax identifiers."""

from reportlab.lib.colors import Color

SUPPLIERS = {
    "Maroc Digital": {
        "initials": "MD",
        "lines": ("18, rue Ibnou Khaldoun", "20100 Casablanca"),
        "country": {"fr": "Maroc", "en": "Morocco"},
        "phone": "+212 522 45 18 20",
        "email": "comptabilite@maroc-digital.example",
    },
    "Casablanca Electronics": {
        "initials": "CE",
        "lines": ("27, boulevard Zerktouni", "20250 Casablanca"),
        "country": {"fr": "Maroc", "en": "Morocco"},
        "phone": "+212 522 36 11 07",
        "email": "billing@casablanca-electronics.example",
    },
    "Euro Supplies": {
        "initials": "ES",
        "lines": ("14, rue de la Bourse", "69002 Lyon"),
        "country": {"fr": "France", "en": "France"},
        "phone": "+33 4 72 10 18 40",
        "email": "accounts@euro-supplies.example",
    },
    "North Africa Solutions": {
        "initials": "NA",
        "lines": ("6, avenue Hassan II", "90000 Tanger"),
        "country": {"fr": "Maroc", "en": "Morocco"},
        "phone": "+212 539 32 18 40",
        "email": "billing@north-africa.example",
    },
    "Global Systems": {
        "initials": "GS",
        "lines": ("22, calle de Alcalá", "28014 Madrid"),
        "country": {"fr": "Espagne", "en": "Spain"},
        "phone": "+34 91 425 18 20",
        "email": "accounts@global-systems.example",
    },
    "Maghreb Office": {
        "initials": "MO",
        "lines": ("3, rue Patrice Lumumba", "10000 Rabat"),
        "country": {"fr": "Maroc", "en": "Morocco"},
        "phone": "+212 537 20 14 08",
        "email": "factures@maghreb-office.example",
    },
    "Atlas Tech": {
        "initials": "AT",
        "lines": ("11, boulevard d'Anfa", "20250 Casablanca"),
        "country": {"fr": "Maroc", "en": "Morocco"},
        "phone": "+212 522 48 10 33",
        "email": "billing@atlas-tech.example",
    },
    "Techno Distribution": {
        "initials": "TD",
        "lines": ("8, avenue des FAR", "10000 Rabat"),
        "country": {"fr": "Maroc", "en": "Morocco"},
        "phone": "+212 537 70 12 29",
        "email": "factures@techno-distribution.example",
    },
    "Sahara Import": {
        "initials": "SI",
        "lines": ("2, rue de la Poste", "80000 Agadir"),
        "country": {"fr": "Maroc", "en": "Morocco"},
        "phone": "+212 528 84 21 09",
        "email": "contact@sahara-import.example",
    },
}

ACCENTS = {
    "Maghreb Office": Color(0.45, 0.16, 0.22),
    "Atlas Tech": Color(0.22, 0.33, 0.46),
    "Techno Distribution": Color(0.11, 0.30, 0.52),
    "North Africa Solutions": Color(0.55, 0.34, 0.10),
    "Global Systems": Color(0.14, 0.36, 0.26),
}

BUYER = {
    "name": "Atelier Horizon SARL",
    "lines": ("45, rue des Consuls", "10000 Rabat"),
    "country": {"fr": "Maroc", "en": "Morocco"},
}


def supplier_block(name, language):
    entry = SUPPLIERS[name]
    return (
        name,
        *entry["lines"],
        entry["country"][language],
        entry["phone"],
        entry["email"],
    )


def buyer_block(language):
    return (
        BUYER["name"],
        *BUYER["lines"],
        BUYER["country"][language],
    )
