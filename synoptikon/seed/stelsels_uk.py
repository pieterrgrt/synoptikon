"""Schotland en Noord-Ierland (#286). Bron: legislation.gov.uk, zie `importers/register.py`; EN staat in `seed/stelsels.py`."""

# code, naam, taal, toelichting, actief, rechtsfamilie (zelfde vorm als seed/stelsels.py)
STELSELS = [
    ("SC", "Schotland", "en", "Gemengd stelsel: ongecodificeerd Schots privaatrecht met civielrechtelijke wortels, naast common law; Acts of the Scottish Parliament via legislation.gov.uk", True, "gemengd"),
    ("GB-NIR", "Noord-Ierland", "en", "Common law; kernwetten als Orders in Council (Northern Ireland Orders), geconsolideerd via legislation.gov.uk", True, "common_law"),
]

SYSTEMATIEK = {}

SOORT = {"SC": "deelstaat", "GB-NIR": "deelstaat"}
