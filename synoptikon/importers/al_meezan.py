"""QA: Al Meezan, de wettenbank van het ministerie van Justitie van Qatar (#272).

De site almeezan.qa is een JavaScript-app; ze haalt de teksten zonder inloggen uit
`https://api.moj.gov.qa/api/v1/Legislation/<guid>`. Met `Accept-Language: ar` is alles Arabisch (de Akoma
Ntoso-export mengt er Engelse vertalingen doorheen en blijft daarom ongebruikt). robots.txt van almeezan.qa staat
alles toe, api.moj.gov.qa heeft er geen (404), gecontroleerd op 23-12-2026. Eén verzoek per wet.

`data.sections` is een boom van boeken en hoofdstukken (`title`, `sections`, `almawad`). Een artikel heeft `title`
("مادة 10", "مادة 3 معدلة", "مادة 77 (77 مكرراً)"), `description` (HTML), `isCancel` en `publishDate`. Ingetrokken
artikelen en de artikelen van de uitvaardigingswet ("(إصدار)") tellen niet mee.

Versie: de jongste `publishDate` onder de artikelen.
"""
from __future__ import annotations

import html
import json
import re

from . import Artikel, Geparseerd
from .http import client

API = "https://api.moj.gov.qa/api/v1/Legislation/"
PAGINA = "https://www.almeezan.qa/legislations/"  # wat de lezer opent; de API geeft kale JSON
_TITEL = re.compile(r"^مادة\s*(\d+)\s*(.*)$")


def _tekst(fragment: str) -> str:
    fragment = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr)>", "\n", fragment)
    tekst = html.unescape(re.sub(r"<[^>]+>", "", fragment)).replace("\xa0", " ")
    regels = (re.sub(r"\s+", " ", r).strip() for r in tekst.split("\n"))
    return "\n\n".join(r for r in regels if r)


def _artikelen(secties: list[dict], pad: tuple[str, ...] = ()):
    for sectie in secties or []:
        hier = pad + (" ".join((sectie.get("title") or "").split()),)
        for artikel in sectie.get("almawad") or []:
            yield " › ".join(p for p in hier if p) or None, artikel
        yield from _artikelen(sectie.get("sections"), hier)


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    wet = json.loads(data)["data"]
    artikelen: list[Artikel] = []
    datums: list[str] = []
    for pad, a in _artikelen(wet["sections"]):
        kop = " ".join((a.get("title") or "").split())
        m = _TITEL.match(kop)
        if not m or a.get("isCancel") or "إصدار" in m[2] or "ملغاة" in m[2]:
            continue
        # "77 (77 مكرراً)" en "مكررا 2": het herhaalde artikel krijgt "77 مكرر" of "77 مكرر 2".
        extra = m[2].split("مكرر", 1)
        nummer = m[1]
        if len(extra) == 2:
            volg = re.search(r"\d+", extra[1])
            nummer += " مكرر" + (f" {volg[0]}" if volg else "")
        tekst = _tekst(a.get("description") or "")
        if not tekst:
            continue
        artikelen.append(Artikel(nummer=nummer, tekst=tekst, pad=pad))
        if a.get("publishDate"):
            datums.append(a["publishDate"][:10])
    versie = max(datums) if datums else (wet.get("publishDate") or "")[:10]
    return Geparseerd(wet_id=wet_id, titel=titel or " ".join(wet["title"].split()), versie=versie,
                      bron_url=bron_url or PAGINA + wet_id, artikelen=artikelen, ruw=data, ruw_extensie="json")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(API + wet_id, headers={"Accept-Language": "ar"})
        r.raise_for_status()
    return parse(r.content, wet_id, PAGINA + wet_id, titel)
