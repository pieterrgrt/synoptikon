"""EE: de geldende seadused uit de zoek-API van Riigi Teataja.

`POST https://www.riigiteataja.ee/public-api/api/v1/otsing/tervik-tekst/seadused`
geeft per pagina 30 wetten uit de categorie `seadused` (zonder määrused,
besluiten en verordeningen van lagere overheden), met `id`, `title` en
`reportStatus`. De pagina's gaan met `general.searchAfter` (0, 30, 60 …). We
houden alleen de geldende (`KEHTIV`) wetten over; `KEHTETU` en `TULEVIK` vallen
weg. Geverifieerd op 18-12-2026.
"""
from __future__ import annotations

import time

from .http import client

URL = "https://www.riigiteataja.ee/public-api/api/v1/otsing/tervik-tekst/seadused"
PER_PAGINA = 30
_GELDIG = {None, "KEHTIV"}


def _body(offset: int) -> dict:
    return {
        "general": {
            "searchText": "",
            "searchInTitle": True,
            "searchInText": False,
            "logicalOperator": "AND",
            "morphSearch": False,
            "searchAfter": offset,
            "sort": "pealkiriSort",
            "sortAscending": True,
        },
        "precise": {"status": "KEHTIVAD_KEHTETUTETA"},
    }


def geldende_seadused(haal=None, per_pagina: int = PER_PAGINA) -> set[str]:
    """De aktnummers van alle geldende wetten; `haal(offset) -> dict` is er voor tests."""
    uit: set[str] = set()
    offset = 0
    eerste = True
    c = None if haal is not None else client(timeout=120.0)
    try:
        while True:
            if haal is not None:
                data = haal(offset)
            else:
                if not eerste:
                    time.sleep(1)
                r = c.post(URL, json=_body(offset))
                r.raise_for_status()
                data = r.json()
            items = data.get("results") or []
            for item in items:
                if item.get("reportStatus") in _GELDIG and item.get("id") is not None:
                    uit.add(str(item["id"]))
            if len(items) < per_pagina:
                break
            offset += per_pagina
            eerste = False
    finally:
        if c is not None:
            c.close()
    return uit
