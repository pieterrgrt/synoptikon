"""MN: de lijst van geldende wetten (`Монгол Улсын хууль`) van legalinfo.mn.

De lijstpagina `/mn/law/27` vult zichzelf met `POST /mn/ajaxList/` (`filtercategorytypeid=27`, `isvalid=1`, `page=N`): JSON
met in `Html` per wet een blok met titel, id (`detail?lawId=<id>`), datum van aanneming en datum van inwerkingtreding, 20 per
pagina, en onderaan `Нийт 969` (totaal). Categorie 27 zijn de wetten van het parlement; de Grondwet (26), verdragen (29) en
besluiten vallen erbuiten. Geen robots.txt (404) en geen gebruiksvoorwaarden op de site, alleen een copyrightregel (25-12-2026).

Buiten de lijst van `geldende_wetten` blijven wetten die alleen een andere wet invoeren, wijzigen of intrekken
(`… дагаж мөрдөх журмын тухай`, `… нэмэлт, өөрчлөлт оруулах …`, `… хүчингүй болсонд тооцох …`): geen zelfstandige wetten.
"""
from __future__ import annotations

import html
import json
import re

from .http import client

URL = "https://legalinfo.mn/mn/ajaxList/"
MAX_PAGINAS = 120
_RIJ = re.compile(r'<div class="shine-huuli-content">(.*?)(?=<div class="shine-huuli-content">|\Z)', re.S)
_TITEL = re.compile(r'<a[^>]*href="[^"]*lawId=(\d+)"[^>]*class="act-name[^"]*"[^>]*>(.*?)</a>', re.S)
_DATUM = re.compile(r'data-block="(enacteddate|enforcementdate)">\s*<span>\s*(\d{4}-\d{2}-\d{2})?', re.S)
_TOTAAL = re.compile(r"Нийт\s+(\d+)")
_GEEN = re.compile(r"дагаж\s+мөрдөх|өөрчлөлт\s+оруулах|нэмэлт\s+оруулах|хүчингүй\s+болсон|хүчингүй\s+болгох|"
                   r"хуулийн\s+хэрэгжилтийг\s+түдгэлзүүлэх", re.I)


def lees(data: bytes) -> tuple[list[tuple[str, str, str | None]], int]:
    """Eén antwoord van de lijst: (id, titel, datum van inwerkingtreding) per wet, en het totaal."""
    blok = json.loads(data)["Html"]
    uit = []
    for rij in _RIJ.findall(blok):
        if not (m := _TITEL.search(rij)):
            continue
        titel = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))).strip()
        datums = dict(_DATUM.findall(rij))
        uit.append((m.group(1), titel, datums.get("enforcementdate") or datums.get("enacteddate") or None))
    totaal = _TOTAAL.search(blok)
    return uit, int(totaal.group(1)) if totaal else 0


def _alle() -> list[tuple[str, str, str | None]]:
    uit: dict[str, tuple[str, str, str | None]] = {}
    totaal = gelezen = 0
    with client(timeout=120.0) as c:
        for pagina in range(1, MAX_PAGINAS + 1):
            r = c.post(URL, data={"filtercategorytypeid": "27", "isvalid": "1", "page": str(pagina)})
            r.raise_for_status()
            rijen, totaal = lees(r.content)
            gelezen += len(rijen)
            uit.update((rij[0], rij) for rij in rijen)
            if not rijen or gelezen >= totaal:
                break
    if gelezen < totaal:  # een halve lijst zou wetten als vervallen laten lijken
        raise ValueError(f"legalinfo.mn: {gelezen} van {totaal} wetten in de lijst")
    return list(uit.values())


def zelfstandig(titel: str) -> bool:
    return not _GEEN.search(titel)


def geldende_wetten(rijen: list[tuple[str, str, str | None]] | None = None) -> dict[str, str]:
    """{id: titel} van de geldende zelfstandige wetten; `rijen` voor tests."""
    return {i: titel for i, titel, _ in (_alle() if rijen is None else rijen) if zelfstandig(titel)}
