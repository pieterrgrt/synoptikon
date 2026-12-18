"""LT: de lijst van geldende Įstatymai en de Konstitucija uit de open data van data.gov.lt.

De dataset Teisės aktų registro duomenys (2613) is machineleesbaar via de Spinta-API: elk document heeft
`rusis` en `galioj_busena`. We nemen de Įstatymai en de Konstitucija met status `galioja` en slaan wijzigingswetten
(titels met „pakeitimo”, „papildymo” of „pripažinimo netekusiu galios”) over, net als bij PL en RO. Het kodeks zelf
staat als Įstatymas in de lijst (de goedkeuringswet met het kodeks erin). robots.txt van data.gov.lt: Crawl-delay 5
(nagekeken 18-12-2026).
"""
from __future__ import annotations

import re

from . import lt

URL = lt.DOKUMENTAS
FILTERS = ('rusis="Konstitucija"&galioj_busena="galioja"', 'rusis="Įstatymas"&galioj_busena="galioja"')
LIMIET = 1000
_WIJZIGING = re.compile(r"pakeitimo|papildymo|pripažinimo netekusiu galios", re.I)


def _pagina(flt: str, offset: int, limit: int) -> list[dict]:
    return lt._haal(URL, flt, "select(dokumento_id,pavadinimas)", f"limit({limit})", f"offset({offset})")


def geldende_wetten(haal=None, limit: int = LIMIET) -> set[str]:
    """De dokumento_id's van de geldende wetten; `haal(offset) -> lijst` is er voor tests."""
    uit: set[str] = set()
    if haal is not None:
        offset = 0
        while True:
            rows = haal(offset)
            for r in rows:
                if not _WIJZIGING.search(r.get("pavadinimas") or ""):
                    uit.add(r["dokumento_id"])
            if len(rows) < limit:
                break
            offset += limit
        return uit
    for flt in FILTERS:
        offset = 0
        while True:
            rows = _pagina(flt, offset, limit)
            for r in rows:
                if not _WIJZIGING.search(r.get("pavadinimas") or ""):
                    uit.add(r["dokumento_id"])
            if len(rows) < limit:
                break
            offset += limit
    return uit
