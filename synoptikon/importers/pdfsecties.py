"""Common-law-wetten als pdf met tekstlaag: secties met "8 Opschrift" op een eigen regel (#318).

Nu: de grondwet van Zimbabwe (Veritas, een stichting; robots.txt: Crawl-delay 10, 23-12-2026) en die van Vanuatu
(parliament.gov.vu, geen robots.txt, 23-12-2026).
"""
from __future__ import annotations

import re

from . import Artikel, Geparseerd, pdftekst
from .http import client

BRONNEN: dict[str, tuple[str, str]] = {
    "zw-constitution": ("https://www.veritaszim.net/sites/veritas_d/files/Constitution%20Consolidated%20%282023%29.pdf",
                        "geconsolideerd 2023 (Veritas)"),
    "vu-constitution": ("https://parliament.gov.vu/documents/Constitution_of_Vanuatu.pdf",
                        "Consolidated Edition 2020 (Parliament of Vanuatu)"),
}
_KOP = re.compile(r"^(\d{1,3}[A-Z]?)\.? +([A-Z“‘\"].*)$")
_BIJLAGE = re.compile(r"^(?:(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH)\s+SCHEDULE\b.*|[A-Z ]*SCHEDULE|SCHEDULE\s+\d+\s*(?:\(.*)?)$")
_VOETNOOTCIJFER = re.compile(r"(?<=[A-Za-z][,;])\d(?=\s|$)")
# een opschrift dat hierop eindigt, loopt op de volgende regel door
_DOORLOOP = re.compile(r"(?:-|\b(?:of|or|and|the|to|in|on|for|from|with|by|a|an))$")
_NIVEAU = re.compile(r"^(CHAPTER|PART|Part)\s+[\dIVXL]+(?:\s*[–-]\s.*)?$")
_RUIS = re.compile(r"^(?:\d{1,4}|_{5,}.*|CONSTITUTION OF ZIMBABWE|(?:CONSTITUTION|LAWS) OF THE REPUBLIC OF VANUATU|Consolidated Edition \d{4}|\d{1,2} (?:This (?:should|section|is)|The 22nd August, 2013,) .*)$")


def artikelen(regels: list[str]) -> list[Artikel]:
    """De inhoudsopgave heeft dezelfde koppen: elke reeks vanaf 1 apart, de reeks met de meeste tekst telt."""
    reeksen: list[list[tuple[Artikel, list[str]]]] = [[]]
    niveaus: dict[str, str] = {}
    open_niveau: str | None = None
    vorige = 0
    preambule = False
    for regel in (" ".join(r.split()) for r in regels):
        if not regel or _RUIS.match(regel):
            continue
        if _BIJLAGE.match(regel):
            vorige = 10_000  # bijlagen: niets meer tot een nieuwe reeks
            continue
        if regel == "PREAMBLE":
            open_niveau, preambule = None, True  # hoort bij geen artikel; loopt tot de volgende kop
            continue
        if _NIVEAU.match(regel):
            open_niveau = regel.split()[0].upper()
            if open_niveau == "CHAPTER":
                niveaus.clear()
            niveaus[open_niveau] = regel
            continue
        if open_niveau and regel.isupper():
            niveaus[open_niveau] += " " + regel
            continue
        open_niveau = None
        # een opschrift eindigt niet op een punt; "1 This should be read as …." is een voetnoot
        kop = None if regel.endswith(".") and not regel.endswith("etc.") else _KOP.match(regel)
        if kop:
            n = int(re.match(r"\d+", kop.group(1)).group())
            if n == 1:
                reeksen.append([])
                vorige = 0
            if vorige < n <= vorige + 3 or (n == vorige and kop.group(1)[-1].isalpha()):
                vorige = n
                pad = " › ".join(niveaus.values()) or None
                preambule = False
                reeksen[-1].append((Artikel(nummer=kop.group(1), opschrift=kop.group(2), tekst="", pad=pad), []))
                continue
        if reeksen[-1] and vorige < 10_000 and not preambule:
            artikel = reeksen[-1][-1][0]
            if not reeksen[-1][-1][1] and (_DOORLOOP.search(artikel.opschrift)
                                           or (regel[0].islower() and len(regel) < 60 and regel[-1] not in ".;:—")
                                           # een los woord als "Court" of "Commission"
                                           or (len(regel.split()) <= 2 and regel.replace(" ", "").isalpha() and regel[0].isupper())):
                artikel.opschrift += ("" if artikel.opschrift.endswith("-") else " ") + regel
                continue
            tekst = reeksen[-1][-1][1]
            if tekst and not re.match(r"^\(\w{1,5}\)", regel) and not tekst[-1].endswith((".", ";", ":", "—")):
                tekst[-1] += " " + regel
            else:
                tekst.append(regel)
    beste = max(reeksen, key=lambda reeks: sum(len(x) for _, t in reeks for x in t))
    for artikel, tekst in beste:
        artikel.tekst = _VOETNOOTCIJFER.sub("", "\n\n".join(tekst))
    return [a for a, _ in beste if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    url, versie = BRONNEN[wet_id]
    regels = [r for pagina in pdftekst.regels(data) for r in pagina]
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=url,
                      artikelen=artikelen(regels), ruw=data, ruw_extensie="pdf")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(BRONNEN[wet_id][0])
        r.raise_for_status()
        return parse(r.content, wet_id, titel=titel)
