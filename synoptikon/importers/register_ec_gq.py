"""Registerregels voor Ecuador en Equatoriaal-Guinea (#315): de grondwet als pdf met tekstlaag (importer `pdfwet`).

EC: Asamblea Nacional (robots.txt: Crawl-delay 1, /sites/default/files/ niet uitgesloten, 23-12-2026). De wetboeken staan
daar alleen als oorspronkelijke publicatie in het Registro Oficial, niet geconsolideerd, en ontbreken daarom.
GQ: Boletín Oficial del Estado (boe.gob.gq; robots.txt sluit /files/ niet uit, 23-12-2026). Geen wetboeken gevonden.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("EC", "CRE", "pdfwet", "ec-constitucion", "Constitución de la República del Ecuador", systematiek=True),
    Wet("GQ", "LFGE", "pdfwet", "gq-ley-fundamental", "Ley Fundamental de Guinea Ecuatorial", systematiek=True),
]
