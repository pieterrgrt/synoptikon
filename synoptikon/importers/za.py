"""ZA: geconsolideerde wetgeving uit de pdf's van justice.gov.za.

De Departement van Justice and Constitutional Development biedt op
``/legislation/acts/acts_full.html`` per wet een directe Engelse pdf aan. De
bestanden hebben een tekstlaag en vermelden ``as amended by``. De inhoudsopgave
en de schedules horen niet bij de secties die we als artikelen opslaan.

robots.txt (opnieuw nagekeken 17-12-2026) verbiedt alleen onder meer /admin/,
/login/, /cart/, /checkout/, /search/ en /cgi-bin/; de gebruikte pdf-paden zijn
toegestaan. Ook gov.za is die dag gecontroleerd: /sites/default/files/ valt niet
onder een verbod. Die tweede bron is niet nodig voor de geconsolideerde teksten.
De Justice-voorwaarden staan alleen niet-commercieel hergebruik toe; zie
services/gegevensbronnen.py. `haal_op` vraagt daar na of het mag en doet
anders geen verzoek (SYNOPTIKON_COMMERCIEEL=1).
"""
from __future__ import annotations

import re

from ..config import settings
from ..services import gegevensbronnen
from . import Artikel, Geparseerd, ImportOvergeslagen, pdftekst
from .http import client

ACTS = "https://www.justice.gov.za/legislation/acts"

_SECTIE = re.compile(r"^(\d{1,3}[A-Z]{0,2})\.?\s+([A-Z].*|\.{2,})$")
_CHAPTER = re.compile(r"^CHAPTER\s+(\d+|[IVXLCDM]+)$")
_PART = re.compile(r"^Part\s+[A-Z]$")
_GROEP = re.compile(r"^[A-Z0-9 ,&'’()/\-\s]+\(ss?\s+\d")
_SCHEDULE = re.compile(r"^Schedule(?:\s+\d+[A-Z]?)?$")
_ALINEA = re.compile(r"^\((?:\d+|[a-z])\)")
_JUTA = re.compile(r"^(?:©\s*\d{4}\s+Juta\b|Downloaded:|Page\s+\d+\s+of\s+\d+|\d{4}/\d{2}/\d{2}http)")
_DOWNLOAD = re.compile(
    r"Downloaded:.*?\b(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(\d{1,2})\s+(\d{4})"
)
_OUDE_DATUM = re.compile(r"\b(\d{4})/(\d{2})/(\d{2})(?=http)")
_MAANDEN = {
    "January": 1, "February": 2, "March": 3, "April": 4,
    "May": 5, "June": 6, "July": 7, "August": 8,
    "September": 9, "October": 10, "November": 11, "December": 12,
}


def _haal(url: str) -> bytes:
    """Eén pdf; een aparte netwerkgrens maakt `haal_op` zonder netwerk te testen."""
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def _schone_pagina(pagina: list[str], nummer: int) -> list[str]:
    """Verwijder Juta-voetregels, voetnootblokken en het losse paginanummer."""
    regels = []
    i = 0
    while i < len(pagina):
        regel = pagina[i].strip()
        voetnoot = re.match(r"^\s{4,}\d+\s{2,}\S", pagina[i]) or (
            regel.isdigit() and i + 1 < len(pagina) and pagina[i + 1].startswith(("    ", "\t")))
        if voetnoot:
            # In de Juta-html staat een redactionele voetnoot als een los cijfer
            # met daarna een ingesprongen blok (afhankelijk van pypdf op dezelfde
            # of op de volgende regel). Anders wordt '2' plus zijn noot een sectie.
            if not regel.isdigit():
                i += 1
            while i < len(pagina) and pagina[i].strip():
                i += 1
            continue
        if regel and not _JUTA.match(regel):
            regels.append(regel)
        i += 1
    if regels and regels[-1] == str(nummer):
        regels.pop()
    return regels


def _sectienummer(regel: str) -> tuple[str, str] | None:
    m = _SECTIE.match(regel)
    return (m.group(1), m.group(2).strip()) if m else None


def _sleutel(nummer: str) -> tuple[int, str]:
    m = re.fullmatch(r"(\d+)([A-Z]*)", nummer)
    return int(m.group(1)), m.group(2)


def _begin(regels: list[str]) -> int:
    """Sla de inhoudsopgave over, ook als die ná 'ACT' nog wordt herhaald."""
    chapters = []
    for i, regel in enumerate(regels):
        m = _CHAPTER.fullmatch(regel)
        if not m or m.group(1) not in ("1", "I"):
            continue
        # In de echte tekst volgt binnen enkele regels sectie 1 met haar
        # opschrift op dezelfde regel; in de inhoudsopgave staan die los.
        if any((s := _sectienummer(volgende)) and _sleutel(s[0]) == (1, "")
               for volgende in regels[i + 1:i + 16]):
            chapters.append(i)
    if chapters:
        return chapters[-1]
    act = next((i for i, regel in enumerate(regels) if regel == "ACT"), None)
    if act is not None:
        return act + 1
    return 0


def _datum(paginas: list[list[str]]) -> str | None:
    """De downloaddatum van de bronpdf, niet een vermeende wetgevingsdatum."""
    for pagina in paginas:
        for regel in pagina:
            m = _DOWNLOAD.search(regel)
            if m:
                maand, dag, jaar = m.groups()
                return f"{int(jaar):04d}-{_MAANDEN[maand]:02d}-{int(dag):02d}"
            m = _OUDE_DATUM.search(regel)
            if m:
                return "-".join(m.groups())
    return None


def _tekst(regels: list[str]) -> str:
    uit = ""
    for regel in regels:
        if not uit:
            uit = regel
        elif (len(uit) > 1 and uit.endswith("-") and uit[-2].isalpha()
              and regel[0].islower() and not regel.startswith(("or ", "and "))):
            uit = uit[:-1] + regel
        elif _ALINEA.match(regel):
            uit += "\n\n" + regel
        else:
            uit += " " + regel
    # pypdf zet sommige leestekens uit de html-bron op een eigen regel.
    return re.sub(r"\s+([.,;:!?)\]])", r"\1", uit).strip()


def _met_titel(regels: list[str], i: int) -> tuple[str, int]:
    """Een Chapter/Part-regel en zijn titel vormen samen één padniveau."""
    if i + 1 < len(regels):
        volgende = regels[i + 1]
        if not (_CHAPTER.fullmatch(volgende) or _PART.fullmatch(volgende)
                or _sectienummer(volgende) or _SCHEDULE.fullmatch(volgende)):
            return f"{regels[i]} · {volgende}", i + 1
    return regels[i], i


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    paginas = pdftekst.regels(data)
    schone_paginas = [_schone_pagina(p, i) for i, p in enumerate(paginas, 1)]
    regels = [regel for pagina in schone_paginas for regel in pagina]
    regels = regels[_begin(regels):]

    artikelen: list[Artikel] = []
    nummer: str | None = None
    opschrift: str | None = None
    tekstregels: list[str] = []
    pad: str | None = None
    chapter: str | None = None
    part: str | None = None
    vorige: tuple[int, str] | None = None

    def beëindig() -> None:
        nonlocal nummer, opschrift, tekstregels, pad
        if nummer is not None:
            artikelen.append(Artikel(nummer=nummer, opschrift=opschrift,
                                     tekst=_tekst(tekstregels), pad=pad))
        nummer, opschrift, tekstregels, pad = None, None, [], None

    i = 0
    while i < len(regels):
        regel = regels[i]
        if _SCHEDULE.fullmatch(regel) and nummer is not None and (opschrift or "").startswith("Short title"):
            break

        if _CHAPTER.fullmatch(regel):
            beëindig()
            chapter, i = _met_titel(regels, i)
            part = None
        elif _PART.fullmatch(regel):
            beëindig()
            part, i = _met_titel(regels, i)
        else:
            sectie = _sectienummer(regel)
            nieuwe_sectie = False
            if sectie:
                sleutel = _sleutel(sectie[0])
                nieuwe_sectie = (vorige is None and sleutel == (1, "")) or (vorige is not None and sleutel > vorige)
            if nieuwe_sectie:
                beëindig()
                nummer = sectie[0]
                opschrift = sectie[1] if re.search(r"\w", sectie[1]) else None
                pad = " › ".join(n for n in (chapter, part) if n) or None
                vorige = _sleutel(nummer)
            elif _GROEP.match(regel):
                # De oudere Arbitration-pdf gebruikt ongenummerde hoofdgroepen.
                beëindig()
                part = regel
            elif nummer is not None:
                if not tekstregels and opschrift and regel[:1].islower():
                    # In de oude pdf loopt een lang sectieopschrift soms door op
                    # de volgende regel ("thereto", "commencing ...").
                    opschrift += " " + regel
                else:
                    tekstregels.append(regel)
        i += 1
    beëindig()

    aanvang = "\n".join(regel for pagina in paginas[:8] for regel in pagina)
    geconsolideerd = bool(re.search(r"\bas\s+amended\s+by\b", aanvang, re.I))
    gevonden_versie = _datum(paginas) or versie or ""
    if not geconsolideerd and "oorspronkelijke tekst" not in gevonden_versie:
        gevonden_versie = f"oorspronkelijke tekst ({gevonden_versie})" if gevonden_versie else "oorspronkelijke tekst"

    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=gevonden_versie,
        bron_url=bron_url or f"{ACTS}/{wet_id}.pdf",
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="pdf",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = f"{ACTS}/{wet_id}.pdf"
    if not gegevensbronnen.mag_importeren(url, commercieel=settings.commercieel):
        raise ImportOvergeslagen("justice.gov.za staat alleen niet-commercieel gebruik toe")
    return parse(_haal(url), wet_id, bron_url=url, titel=titel)
