"""Registerregels voor Pakistan, Namibië en Bhutan (#312). Teksten zijn pdf's met tekstlaag.

PK: The Pakistan Code van het Ministry of Law and Justice (robots.txt sluit alleen Googlebot uit van /pdffiles/;
disclaimer: onder herziening, alleen ter informatie). BT: Judiciary of Bhutan (robots.txt laat alles toe). De
grondwet en de Companies Act 2016 gaven er op 23-12-2026 een 404 en de pdf van de Consumer Protection Act had alleen
Dzongkha; ze ontbreken. NA: Legal Assistance Centre, een stichting (robots.txt laat alles toe, "All Rights Reserved");
alleen de grondwet, de overige wetten staan er met redactionele annotaties van de stichting.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("PK", afk, "pdfinline", i, t, systematiek=True) for afk, i, t in [
        ("CONST", "pk-constitution", "Constitution of the Islamic Republic of Pakistan"),
        ("CA", "pk-contract", "Contract Act, 1872"),
        ("SGA", "pk-sale", "Sale of Goods Act, 1930"),
        ("CPC", "pk-civil-procedure", "Code of Civil Procedure, 1908"),
        ("COA", "pk-companies", "Companies Act, 2017"),
    ]],
    Wet("NA", "CONST", "pdfwet", "na-constitution", "Constitution of the Republic of Namibia", systematiek=True),
    *[Wet("BT", afk, "pdfinline", i, t, systematiek=True) for afk, i, t in [
        ("CA", "bt-contract", "Contract Act of Bhutan 2013"),
        ("SGA", "bt-sale", "Commercial Sale of Goods Act 2001"),
        ("EA", "bt-evidence", "Evidence Act of Bhutan 2005"),
        ("CCPC", "bt-procedure", "Civil and Criminal Procedure Code of Bhutan 2001"),
    ]],
]
