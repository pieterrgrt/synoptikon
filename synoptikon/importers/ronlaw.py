"""NR: de Laws of Naoero (geconsolideerd) via de zoek-API van RonLaw (ronlaw.gov.nr) (#317).

De site is een app; zijn eigen ``/api/pdf/search`` geeft per wet de tekst per pagina. Het id is de titel zoals in
de bestandsnaam ("Limitation Act 2017"); de hoogste ``_serv<n>`` is de laatste consolidatie. Geen robots.txt
(23-12-2026).
"""
from __future__ import annotations

import json
import re

from . import Artikel, Geparseerd
from .http import client

API = "https://ronlaw.gov.nr/api/pdf/search"
SITE = "https://ronlaw.gov.nr/"

# drukkersresten en kop- en voetregels van de losbladige uitgave
_RUIS = re.compile(r"^(?:Service \d|Job: |Page: \d|bwpageid|bwservice|\[The next page|LAWS OF THE REPUBLIC|\s*$)"
                   r"|^(?:(?:ss?|Article) \d+[A-Z]*(?:[-–]\d+[A-Z]*)? [A-Z ,()]+\d{4}|[A-Z][A-Z ,()]+\d{4} (?:ss?|Sch|Article) \d+[A-Z]*|\w+ Sch [A-Z ,()]+\d{4})$")
_KOP = re.compile(r"^(?:Article )?(\d{1,4}[A-Z]{0,3}) {1,3}([A-Z‘'\"“(\[].*)$")
_NIVEAU = re.compile(r"^(CHAPTER|PART|DIVISION|SUBDIVISION|Chapter|Part|Division|Subdivision)\s+[\dIVXLA-Z]{1,6}\b(?:\s*[—–-].*)?$")
_SLOT = re.compile(r"^(?:(?:FIRST |SECOND |THIRD )?SCHEDULE\b|SCHEDULES?$|THE SCHEDULES?$|Schedule(?: \d+)?$|DATED this )")


def artikelen(paginas: list[str], titel: str = "") -> list[Artikel]:
    regels: list[str] = []
    for pagina in paginas:
        if ". . . ." in pagina or "TABLE OF AMENDMENTS" in pagina or "TABLE OF PROVISIONS" in pagina:
            continue
        for regel in pagina.split("\n"):
            regel = " ".join(regel.split())
            if not _RUIS.search(regel) and regel.lower() != titel.lower():
                regels.append(regel)
    uit: list[tuple[Artikel, list[str]]] = []
    niveaus: dict[str, str] = {}
    vorige = 0
    open_niveau = None
    for regel in regels:
        kop = _KOP.match(regel)
        if kop:
            n = int(re.match(r"\d+", kop.group(1)).group())
            # oplopend: anders is het een opsomming of een jaartal aan het begin van een regel
            if (vorige < n <= vorige + 8) or (n == vorige and kop.group(1)[-1].isalpha()):
                vorige = n
                pad = " › ".join(niveaus[r] for r in ("CHAPTER", "PART", "DIVISION", "SUBDIVISION") if r in niveaus) or None
                uit.append((Artikel(nummer=kop.group(1), opschrift=kop.group(2).strip(), tekst="", pad=pad), []))
                open_niveau = None
                continue
        niveau = _NIVEAU.match(regel)
        if niveau:
            rang = niveau.group(1).upper()
            volgorde = ("CHAPTER", "PART", "DIVISION", "SUBDIVISION")
            for r in volgorde[volgorde.index(rang):]:
                niveaus.pop(r, None)
            niveaus[rang] = regel
            open_niveau = rang if not re.search(r"[—–-]", regel) else None
            continue
        if open_niveau and regel == regel.upper():
            niveaus[open_niveau] += " — " + regel
            open_niveau = None
            continue
        if _SLOT.match(regel) and uit:
            break
        if uit and not uit[-1][1] and re.search(r"\b(?:of|the|to|and|for|in)$", uit[-1][0].opschrift):
            uit[-1][0].opschrift += " " + regel  # opschrift over twee regels
            continue
        if uit:
            tekst = uit[-1][1]
            # nieuwe alinea bij een lid of onderdeel of na een volle zin; anders liep de regel door
            if tekst and not re.match(r"^(?:\(\w{1,5}\)|[‘\[])", regel) and not tekst[-1].endswith((".", ";", ":")):
                tekst[-1] += " " + regel
            else:
                tekst.append(regel)
    for artikel, tekst in uit:
        artikel.tekst = "\n\n".join(tekst)
    return [a for a, _ in uit if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    hit = json.loads(data)["hits"]["hits"][0]["_source"]
    paginas = [p["page_content"] for p in sorted(hit["pages"], key=lambda p: p["page_number"])]
    stand = re.findall(r"Date: (\d{1,2}/\d{1,2}/\d{4})", "\n".join(paginas))
    serv = re.search(r"_serv(\d+)", hit["file_path"])
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id,
        versie=f"Laws of Naoero, service {serv.group(1)}" + (f" ({stand[0]})" if stand else "") if serv else "geldende tekst",
        bron_url=SITE, artikelen=artikelen(paginas, titel or wet_id), ruw=data, ruw_extensie="json",
    )


def kies(hits: list[dict], wet_id: str) -> dict:
    """De nieuwste consolidatie van precies deze wet (geen wijzigingswet met dezelfde woorden)."""
    goed = []
    for h in hits:
        naam = h["_source"]["file_path"].rsplit("/", 1)[-1]
        m = re.match(re.escape(wet_id) + r"_serv(\d+)\b", naam, re.I)
        if m:
            goed.append((int(m.group(1)), h))
    if not goed:
        raise ValueError(f"geen geconsolideerde tekst voor {wet_id!r} bij RonLaw")
    return max(goed, key=lambda g: g[0])[1]


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    vraag = {"query": {"bool": {"must": [{"match_phrase": {"title": " ".join(wet_id.split()[:-1])}}]}}, "size": 40}
    with client(timeout=120.0) as c:
        r = c.post(API, json=vraag)
        r.raise_for_status()
        hit = kies(r.json()["hits"]["hits"], wet_id)
    return parse(json.dumps({"hits": {"hits": [hit]}}, ensure_ascii=False).encode(), wet_id, titel=titel)
