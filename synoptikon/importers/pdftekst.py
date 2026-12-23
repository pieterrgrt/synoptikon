"""Kleine, herbruikbare tekstlaag voor pdf-bronnen.

pypdf is pure Python en hoeft geen systeembibliotheek of gerenderde pagina's
te laden; het geheugenverbruik blijft daardoor beperkt tot de pdf en de
geëxtraheerde tekst. Verdere opschoning hoort bij de importer van de bron.
"""
from __future__ import annotations

import io

from pypdf import PdfReader


def regels(data: bytes, spaties: bool = False, opmaak: bool = False) -> list[list[str]]:
    """Geef per pagina de geëxtraheerde tekstregels, zonder verdere bewerking; `spaties` laat spaties aan het eind staan, `opmaak`
    volgt de plaats op de pagina (voor pdf's waarin losse letters van een opsomming anders verschuiven)."""
    reader = PdfReader(io.BytesIO(data))
    return [[regel if spaties else regel.rstrip() for regel in (pagina.extract_text(**({"extraction_mode": "layout"} if opmaak else {})) or "").split("\n")]
            for pagina in reader.pages]
