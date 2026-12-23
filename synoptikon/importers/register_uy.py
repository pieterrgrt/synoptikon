"""Registerregels voor Uruguay (#224). Bron: IMPO (impo.com.uy/bases), de Constitución de 1967 als HTML-pagina.

robots.txt (22-12-2026) vraagt Crawl-delay 10 en sluit /bases/constitucion niet uit. De Código Civil en andere codes
staan op IMPO niet als open tekst (de pagina is een verkoopfolder van de betaalde uitgave); die ontbreken dus.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("UY", "CRU", "impo", "constitucion/1967-1967", "Constitución de la República Oriental del Uruguay", systematiek=True),
]
