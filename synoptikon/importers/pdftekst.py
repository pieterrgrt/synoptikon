"""Kleine, herbruikbare tekstlaag voor pdf-bronnen.

pypdf is pure Python en hoeft geen systeembibliotheek of gerenderde pagina's
te laden; het geheugenverbruik blijft daardoor beperkt tot de pdf en de
geëxtraheerde tekst. Verdere opschoning hoort bij de importer van de bron.
"""
from __future__ import annotations

import io

from pypdf import PdfReader


def regels(data: bytes, spaties: bool = False) -> list[list[str]]:
    """Geef per pagina de geëxtraheerde tekstregels, zonder verdere bewerking; `spaties` laat spaties aan het eind staan."""
    reader = PdfReader(io.BytesIO(data))
    return [[regel if spaties else regel.rstrip() for regel in (pagina.extract_text() or "").split("\n")]
            for pagina in reader.pages]
