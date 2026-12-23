"""Registerregels voor Cambodja (#315). Bron: Council for the Development of Cambodia (robots.txt laat het toe,
23-12-2026): Engelse vertalingen als pdf met tekstlaag, geen officiële tekst (importer `pdfwet`). Het Burgerlijk
Wetboek van 2007 is daar niet gevonden. De grondwet ontbreekt: de pdf daar is de tekst van 1993, zonder de latere
herzieningen.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("KH", afk, "pdfwet", i, t, systematiek=True) for afk, i, t in [
        ("LCE", "kh-companies", "Law on Commercial Enterprises"),
        ("D38", "kh-contract", "Decree 38 on Contract and Other Liabilities"),
    ]],
]
