"""OHADA als eigen supranationaal stelsel (#225): alleen inventaris en bronregels, geen tekstimport.

De Actes uniformes liggen op biblio.ohada.org als scans zonder tekstlaag; ohada.com sluit alles uit in robots.txt.
"""
from __future__ import annotations

# code, naam, taal, toelichting, actief, rechtsfamilie (zelfde vorm als seed/stelsels.py)
STELSELS = [
    ("OHADA", "OHADA", "fr",
     "Organisation pour l'harmonisation en Afrique du droit des affaires: Actes uniformes (handelsrecht, vennootschappen, zekerheden, insolventie, arbitrage); alleen inventaris, geen tekstimport (scans zonder tekstlaag)",
     True, "supranationaal"),
]

SYSTEMATIEK = {}

SOORT = {"OHADA": "supranationaal"}
