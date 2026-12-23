"""Registerregels voor de Seychellen (#313), stelselcode SYC (SC is Schotland). Importer `enwet`.

Judiciary of Seychelles (judiciary.sc; robots.txt sluit alleen /wp-admin/ uit): Civil Code en Code of Civil Procedure in
de opmaak van Laws.Africa (CC BY 4.0) en de grondwet. Official Gazette (gazette.sc; robots.txt laat het toe): de Data
Protection Act zoals aangenomen. Een geldende vennootschaps- en consumentenwet is nog niet toegevoegd (23-12-2026).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("SYC", afk, "enwet", i, t, systematiek=True) for afk, i, t in [
        ("SeyCon", "sc-constitution", "Constitution of the Republic of Seychelles"),
        ("SeyCC", "sc-civil-code", "Civil Code of Seychelles"),
        ("SeyCCP", "sc-civil-procedure", "Seychelles Code of Civil Procedure"),
        ("SeyDPA", "sc-data-protection", "Data Protection Act 2023 (Seychelles)"),
    ]
]
