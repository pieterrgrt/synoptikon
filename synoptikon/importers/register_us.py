"""Register van de zes titels van de United States Code die Synoptikon importeert.

Bron: Office of the Law Revision Counsel (uscode.house.gov), USLM-XML per titel, geconsolideerd tot de laatste
release point (de downloadpagina noemt de zip per release point; de importer zoekt die zelf). Waarom deze bron: de
officiële, geconsolideerde tekst van de federale wetgeving, machineleesbaar per titel en zonder sleutel. Licentie:
werk van de federale overheid, geen auteursrecht (17 U.S.C. § 105), dus vrij te hergebruiken.

De zes titels die het vermogens- en handelsrecht dragen: arbitrage, faillissementsrecht, handel en consumenten-
bescherming (o.a. FTC Act en FCRA), auteursrecht, de rechterlijke organisatie en octrooirecht.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("US", "9 U.S.C.", "uscode", "usc9", "Title 9 — Arbitration", systematiek=True),
    Wet("US", "11 U.S.C.", "uscode", "usc11", "Title 11 — Bankruptcy", systematiek=True),
    Wet("US", "15 U.S.C.", "uscode", "usc15", "Title 15 — Commerce and Trade", systematiek=True),
    Wet("US", "17 U.S.C.", "uscode", "usc17", "Title 17 — Copyright", systematiek=True),
    Wet("US", "28 U.S.C.", "uscode", "usc28", "Title 28 — Judiciary and Judicial Procedure", systematiek=True),
    Wet("US", "35 U.S.C.", "uscode", "usc35", "Title 35 — Patents", systematiek=True),
]
