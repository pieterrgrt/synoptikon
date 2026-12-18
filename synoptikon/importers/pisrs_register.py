"""SI: de lijst van geldende zakoni en de Ustava uit de openbare filter-API van PISRS.

`POST https://pisrs.si/api/filter/filter?cursorMark={cursor}` met dezelfde JSON als de
zoekpagina van PISRS voor "Zakoni": `nazivZbirke=["Register predpisov"]`,
`kategorizacijaAkta=["Zakon#66"]`, `vrstaAkta={osnovniBrezNovele: true}`, en de
titelfilter `zakon*` (zonder `ratifikacij*`). Per pagina komen 10 treffers terug met
`nextCursorMark`; we lopen door tot de cursor niet meer verandert. Alleen statussen
`Veljaven predpis` tellen mee, en novelen (`Zakon o spremembah in dopolnitvah …`,
`spremembi`, `dopolnitvi`) vallen weg omdat ze geen zelfstandige wetten zijn om te
vergelijken. De Ustava (`kategorizacijaAkta=["Ustava#65"]`) telt één keer mee.

`robots.txt` van pisrs.si staat alles toe behalve `/iskanje` (nagekeken 18-12-2026);
de filter-API is openbaar en vraagt geen sleutel. Peildatum 18-12-2026.
"""
from __future__ import annotations

import re

from .http import client

URL = "https://pisrs.si/api/filter/filter"
ZOEK_VRSTA = {
    "nazivZbirke": ["Register predpisov"],
    "kategorizacijaAkta": ["Zakon#66"],
    "vrstaAkta": {"osnovniBrezNovele": True},
    "besedilo": {"word1": "zakon*", "word2": "ratifikacij*", "word1InTitle": True,
                 "word2InTitle": True, "filterQualifier": "NOT"},
}
ZOEK_USTAVA = {
    "nazivZbirke": ["Register predpisov"],
    "kategorizacijaAkta": ["Ustava#65"],
}
_NOVELA = re.compile(r"\b(?:spremembah?|dopolnitvah?|spremembi|dopolnitvi|spremembo|dopolnitev)\b", re.I)
_VELJAVEN = "veljaven predpis"


def _loop(haal) -> set[str]:
    uit: set[str] = set()
    for payload in (ZOEK_VRSTA, ZOEK_USTAVA):
        cursor = "*"
        while True:
            data = haal(payload, cursor)
            seznam = data.get("seznam") or []
            for item in seznam:
                semafor = ((item.get("semafor") or {}).get("naziv") or "").lower()
                if semafor != _VELJAVEN:
                    continue
                if payload is ZOEK_VRSTA and _NOVELA.search(item.get("nazivAkta") or ""):
                    continue
                if item.get("zunanjiId"):
                    uit.add(item["zunanjiId"])
            volgende = data.get("nextCursorMark")
            if not seznam or not volgende or volgende == cursor:
                break
            cursor = volgende
    return uit


def geldende_zakoni(haal=None) -> set[str]:
    """De PISRS-ids (`zunanjiId`, bijv. ZAKO1263) van de geldende wetten, voor de dekkingsmeting."""
    if haal is not None:
        return _loop(haal)
    with client(timeout=120.0) as c:
        def haal(payload, cursor):
            r = c.post(URL, params={"cursorMark": cursor}, json=payload)
            r.raise_for_status()
            return r.json().get("data") or {}

        return _loop(haal)
