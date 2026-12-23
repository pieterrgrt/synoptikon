"""Kleine, herbruikbare tekstlaag voor pdf-bronnen.

pypdf is pure Python en hoeft geen systeembibliotheek of gerenderde pagina's
te laden; het geheugenverbruik blijft daardoor beperkt tot de pdf en de
geëxtraheerde tekst. Verdere opschoning hoort bij de importer van de bron.
"""
from __future__ import annotations

import io
import re
from math import hypot

from pypdf import PdfReader


def regels(data: bytes, spaties: bool = False, opmaak: bool = False, min_corps: float = 0) -> list[list[str]]:
    """Geef per pagina de geëxtraheerde tekstregels, zonder verdere bewerking; `spaties` laat spaties aan het eind staan, `opmaak`
    volgt de plaats op de pagina (voor pdf's waarin losse letters van een opsomming anders verschuiven). `min_corps`
    laat tekst in een kleiner korps weg: kantlijnkopjes, bronvermeldingen en kopregels."""
    reader = PdfReader(io.BytesIO(data))
    teksten = ((_zonder_klein(pagina, min_corps) if min_corps
                else pagina.extract_text(**({"extraction_mode": "layout"} if opmaak else {})) or "") for pagina in reader.pages)
    return [[regel if spaties else regel.rstrip() for regel in tekst.split("\n")] for tekst in teksten]


_RANG = re.compile(r"\s*(?:st|nd|rd|th)\b")


def _zonder_klein(pagina, min_corps: float) -> str:
    stukken: list[str] = []
    hoogte: list[float] = []  # van het laatst bewaarde stuk

    def bezoek(tekst, cm, tm, _font, corps):
        if tekst.strip():
            # "31st March": na het superscript meldt pypdf de rest van de regel in diens kleine korps
            if corps * hypot(tm[0], tm[1]) * hypot(cm[0], cm[1]) < min_corps and not _RANG.match(tekst):
                if "\n" in tekst:
                    stukken.append("\n")
                return
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            # een nieuwe regel waarvan het regeleinde met de kantlijn is weggevallen
            if hoogte and abs(y - hoogte[-1]) > 2 and stukken and not stukken[-1].endswith("\n") and not tekst.startswith("\n"):
                stukken.append("\n")
            hoogte[:] = [y]
        stukken.append(tekst)

    pagina.extract_text(visitor_text=bezoek)
    return "".join(stukken)
