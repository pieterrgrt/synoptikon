"""Zes internationale organisaties als eigen stelsel (#77): verdragen met staten als partij.

De VN heeft code `UN`, omdat `VN` al Vietnam is (ISO 3166-1) in `bronnen_wereld`.
"""

# code, naam, taal, toelichting, actief, rechtsfamilie (zelfde vorm als seed/stelsels.py)
STELSELS = [
    ("UN", "Verenigde Naties", "en", "Verdragen neergelegd bij de Secretaris-Generaal (Multilateral Treaties Deposited with the Secretary-General)", True, "internationaal"),
    ("RVE", "Raad van Europa", "en", "Verdragen van de Raad van Europa (CETS) die in de Nederlandse Verdragenbank staan, met partijen en voorbehouden", True, "internationaal"),
    ("HCCH", "Haagse Conferentie voor Internationaal Privaatrecht", "en", "Haagse verdragen over internationaal privaatrecht, met statustabellen", True, "internationaal"),
    ("UNIDROIT", "UNIDROIT", "en", "Verdragen en model law van het Internationaal Instituut voor de Unificatie van het Privaatrecht", True, "internationaal"),
    ("UNCITRAL", "UNCITRAL", "en", "Verdragen en model laws van de VN-Commissie voor Internationaal Handelsrecht, waaronder het CISG", True, "internationaal"),
    ("WTO", "Wereldhandelsorganisatie", "en", "De WTO-overeenkomsten (Marrakesh 1994) en hun bijlagen", True, "internationaal"),
]

SYSTEMATIEK = {}

SOORT = {code: "internationaal" for code, *_ in STELSELS}
