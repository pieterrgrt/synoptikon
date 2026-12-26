"""Common-law-wetten als pdf met tekstlaag: secties met "8 Opschrift" op een eigen regel (#318).

Nu: de grondwet en zeven wetten van Zimbabwe (Veritas, een stichting; robots.txt: Crawl-delay 10, 25-12-2026) en de
grondwet van Vanuatu (parliament.gov.vu, geen robots.txt, 23-12-2026). De Insolvency Act (6:07) en de Movable Property
Security Interests Act (14:35) staan bij Veritas alleen als scan met onbetrouwbare OCR en ontbreken daarom.
"""
from __future__ import annotations

import re

from . import Artikel, Geparseerd, pdftekst
from .http import client

_VERITAS = "https://www.veritaszim.net/sites/veritas_d/files/"
BRONNEN: dict[str, tuple[str, str]] = {
    "zw-companies": (_VERITAS + "Companies%20%26%20Other%20Business%20Entities%20Act%20Cap%2024%2C31.pdf",
                     "Act 4 of 2019 (Veritas); latere wijzigingen kunnen ontbreken"),
    "zw-consumer": (_VERITAS + "Consumer%20Protection%20Act.pdf", "Act 5 of 2019 zoals afgekondigd (Veritas)"),
    "zw-data": (_VERITAS + "Cyber%20%26%20Data%20Protection%20Act%20Cap1207%20No%205%20of%202021%20gaz%202022-03-11.pdf",
                "Act 5 of 2021 zoals afgekondigd (Veritas)"),
    "zw-labour": (_VERITAS + "Labour%20Act%20Cap%2028.01.pdf", "bijgewerkt tot 16 september 2025 (Veritas)"),
    "zw-marriages": (_VERITAS + "MARRIAGES%20ACT%20No.%201%20of%202022.pdf", "Act 1 of 2022 zoals afgekondigd (Veritas)"),
    "zw-deeds": (_VERITAS + "DEEDS%20REGISTRIES%20ACT%20%28Updated%29.pdf", "bijgewerkte tekst (Veritas)"),
    "zw-criminal": (_VERITAS + "Crimcode%20%28updated%20to%202023.09%29.pdf", "bijgewerkt tot september 2023 (Veritas)"),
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

# Kopregels, paginanummers en wijzigingsnoten van de wetten van Veritas
_RUIS_ZW = re.compile(r"^(?:No\. ?\d+/\d{4}.*Cap\. ?\d+:\d+|.*Cap\. ?\d+:\d+.*No\. ?\d+/\d{4}|-\s?\d+\s?-|[A-Z ,&()]+ACT \[Chapter \d+:\d+\]|"
                      r"\[(?:Sub)?(?:[Ss]ection|[Pp]aragraph|[Dd]efinition|[Pp]roviso|Short title|Long title|[Pp]art)\b[^\]]*"
                      r"\b(?:Act|SI)\b[^\]]*\])$")
_WET_ZW = {"zw-companies", "zw-consumer", "zw-data", "zw-labour", "zw-marriages", "zw-deeds", "zw-criminal"}


def artikelen(regels: list[str], sprong: int = 3) -> list[Artikel]:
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
        # een opschrift eindigt niet op een punt; "1 This should be read as …." is een voetnoot.
        # Uitzondering: "302 … provisions of this Act." (Companies Act van Zimbabwe)
        kop = None if regel.endswith(".") and not regel.endswith(("etc.", "provisions of this Act.")) else _KOP.match(regel)
        if kop:
            n = int(re.match(r"\d+", kop.group(1)).group())
            if n == 1:
                reeksen.append([])
                vorige = 0
            if vorige < n <= vorige + sprong or (n == vorige and kop.group(1)[-1].isalpha()):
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
    if wet_id in _WET_ZW:
        regels = [r for r in regels if not _RUIS_ZW.match(" ".join(r.split()))]
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=url,
                      artikelen=artikelen(regels, 12 if wet_id == "zw-labour" else 3), ruw=data, ruw_extensie="pdf")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(BRONNEN[wet_id][0])
        r.raise_for_status()
        return parse(r.content, wet_id, titel=titel)
