"""Kleine, herbruikbare tekstlaag voor pdf-bronnen.

pypdf is pure Python en hoeft geen systeembibliotheek of gerenderde pagina's
te laden; het geheugenverbruik blijft daardoor beperkt tot de pdf en de
geëxtraheerde tekst. Verdere opschoning hoort bij de importer van de bron.
"""
from __future__ import annotations

import io
import re
from collections import Counter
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


_NOOT = 0.84  # een voetnoot is hooguit zo groot als dit deel van de gewone letter (een citaat in de tekst is 0,85 of meer)
_NOOTNUMMER = 0.7


def regels_en_noten(data: bytes) -> list[tuple[list[str], list[tuple[str | None, str]]]]:
    """Per pagina de regels en de voetnoten (nummer, tekst) die eronder staan; nummer None = vervolg van de vorige pagina.

    Een voetnoot is te herkennen aan de lettergrootte: het laatste stuk van de pagina in een kleinere letter, met een nog
    kleiner nummer ervoor. Waar dat niet zo is (één lettergrootte, OCR), blijft alles gewone tekst."""
    paginas: list[list[tuple[str, float]]] = []
    letters: Counter[float] = Counter()
    for pagina in PdfReader(io.BytesIO(data)).pages:
        stukken: list[tuple[str, float]] = []

        def stuk(tekst, cm, tm, _font, grootte, stukken=stukken) -> None:
            stukken.append((tekst, round(grootte * abs(tm[3] or 1) * abs(cm[3] or 1), 2)))

        pagina.extract_text(visitor_text=stuk)
        paginas.append(stukken)
        for tekst, grootte in stukken:
            letters[grootte] += len(tekst.strip())
    gewoon = letters.most_common(1)[0][0] if letters else 0
    return [_splits_noten(stukken, gewoon) for stukken in paginas]


def _splits_noten(stukken: list[tuple[str, float]], gewoon: float) -> tuple[list[str], list[tuple[str | None, str]]]:
    i = len(stukken)
    while i and (not stukken[i - 1][0].strip() or stukken[i - 1][1] <= _NOOT * gewoon):
        i -= 1
    # Een nootverwijzing of paginanummer aan het eind is ook klein, maar hoort bij de tekst: de noten beginnen pas bij het
    # eerste stuk met meer dan cijfers, of bij het nummer dat daar op dezelfde regel voor staat.
    tekst_op = next((k for k in range(i, len(stukken)) if re.search(r"[^\d\s]", stukken[k][0])), len(stukken))
    begin = tekst_op
    while begin > i and "\n" not in stukken[begin - 1][0]:
        begin -= 1
    i = begin
    noten: list[list] = []
    for tekst, grootte in stukken[i:]:
        if grootte <= _NOOTNUMMER * gewoon and (m := re.match(r"\s*(\d{1,3})(?!\S)", tekst)):
            noten.append([m.group(1), tekst[m.end():]])
        elif noten:
            noten[-1][1] += tekst
        elif tekst.strip():
            noten.append([None, tekst])
    regels_ = [r.rstrip() for r in "".join(t for t, _ in stukken[:i]).split("\n")]
    return regels_, [(n, " ".join(t.split())) for n, t in noten if t.strip()]
