"""EE: de geldende seadused uit de zoek-API van Riigi Teataja.

`POST https://www.riigiteataja.ee/public-api/api/v1/otsing/tervik-tekst/seadused`
geeft per pagina 30 wetten uit de categorie `seadused` (zonder määrused,
besluiten en verordeningen van lagere overheden), met `id`, `title` en
`reportStatus`. De pagina's gaan met `general.searchAfter` (0, 30, 60 …). We
houden alleen de geldende (`KEHTIV`) wetten over; `KEHTETU` en `TULEVIK` vallen
weg. Geverifieerd op 18-12-2026.

Elke consolidatie krijgt een nieuw aktnummer, dus dat is geen vaste sleutel: na een wijziging zou dezelfde wet er
een tweede keer komen te staan. De sleutel is daarom het nummer van de groep (`groupId`, in de XML
`terviktekstiGrupiID`), dat bij alle versies gelijk blijft. De kernwetten uit `register_ee` houden hun oude sleutel, het
aktnummer waaronder ze al opgeslagen zijn (`KERN`).
"""
from __future__ import annotations

import time
from functools import lru_cache

from .http import client

URL = "https://www.riigiteataja.ee/public-api/api/v1/otsing/tervik-tekst/seadused"
PER_PAGINA = 30
_GELDIG = {None, "KEHTIV"}
# groupId → wet_id in register_ee (25-12-2026)
KERN = {"151381": "111042025003", "155036": "131122024048", "159211": "130062026005", "153569": "104122026017",
        "339043": "107052025017", "318465": "114032025019", "161909": "106072023131", "1032300": "104122026039",
        "148004": "104122026013", "155037": "107052025016"}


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


def geldende_seadused(haal=None, per_pagina: int = PER_PAGINA) -> dict[str, str]:
    """wet_id → aktnummer van de geldende tekst, voor alle geldende wetten; `haal(offset) -> dict` is er voor tests."""
    uit: dict[str, str] = {}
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
                    groep = str(item.get("groupId") or item["id"])
                    uit[KERN.get(groep, groep)] = str(item["id"])
            if len(items) < per_pagina:
                break
            offset += per_pagina
            eerste = False
    finally:
        if c is not None:
            c.close()
    return uit


@lru_cache(maxsize=1)
def stand() -> dict[str, str]:
    """`geldende_seadused`, één keer opgehaald per proces (de bijwerkronde vraagt de lijst meer dan eens)."""
    return geldende_seadused()
