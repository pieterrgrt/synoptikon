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


VET = "\x02"  # voorvoegsel van een regel die vet begint


def grote_regels(data: bytes, minimaal: float) -> list[list[str]]:
    """Als `regels`, maar zonder tekst in een kleiner korps dan `minimaal` punten (voetnoten, voetnootcijfers,
    kopregels). Een regel die vet begint krijgt `VET` ervoor."""
    uit = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        stukken: list[str] = []

        def bezoek(tekst, cm, tm, font, grootte, stukken=stukken):
            groot = abs(grootte * tm[3] * cm[3]) >= minimaal
            vet = "bold" in str((font or {}).get("/BaseFont", "")).lower()
            for i, deel in enumerate(tekst.split("\n")):
                if i:
                    stukken.append("\n")
                if groot and deel:
                    if vet and deel.strip() and (not stukken or "".join(stukken).rsplit("\n", 1)[-1].strip() == ""):
                        stukken.append(VET)
                    stukken.append(deel)

        pagina.extract_text(visitor_text=bezoek)
        uit.append([r.strip() for r in "".join(stukken).split("\n") if r.replace(VET, "").strip()])
    return uit
