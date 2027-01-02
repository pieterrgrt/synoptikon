"""QA: de lijst van alle geldende wetten van Al Meezan (#571), als `wet_id` van `al_meezan` (de guid van de wet).

De zoek-API van het ministerie van Justitie (`api.moj.gov.qa/api/v1/Legislation/search`) geeft per soort een lijst met `status`,
`title` en `id`. Wij nemen de soorten wet (قانون), wetsdecreet (مرسوم بقانون) en grondwet (دستور) met status "قيد التطبيق" (van kracht).
Wijzigingswetten (titel met بتعديل) vallen eruit: hun inhoud zit in de geconsolideerde tekst van de gewijzigde wet. De lijst kost
één verzoek per honderd wetten (dertien op 02-01-2027); de teksten (één verzoek per wet) komen in de nachtronde.

api.moj.gov.qa heeft geen robots.txt (404, nagelezen 02-01-2027); verzoeken gaan met de standaardpauze per host. Een onverwacht
korte lijst geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import re
from collections.abc import Callable

from .http import client

API = "https://api.moj.gov.qa/api/v1/Legislation/search"
SOORTEN = {"قانون": "70cc46ec-b046-4a50-896e-0bc4fccd7e27",
           "مرسوم بقانون": "f76eb33c-cf58-4a9e-8a33-005eecdb09ea",
           "دستور": "090abdc0-f409-4598-bf81-c9433d2cac91"}
VAN_KRACHT = "قيد التطبيق"
WIJZIGING = "بتعديل"
MINSTENS = 400  # stand van 02-01-2027: 483 wetten, wetsdecreten en grondwet (#571)
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `wetten`


def _pagina(soort: str, nr: int) -> dict:
    with client(timeout=60.0) as c:
        r = c.get(API, params={"typeId": SOORTEN[soort], "pageNumber": nr, "pageSize": 100, "lang": 2},
                  headers={"Accept-Language": "ar"})
        r.raise_for_status()
    return r.json()["data"]


def wetten(haal: Callable[[str, int], dict] | None = None) -> dict[str, str]:
    """wet_id → titel van alle geldende wetten; `haal` (`soort, paginanummer → data`) is er voor tests."""
    haal = haal or _pagina
    uit: dict[str, str] = {}
    for soort in SOORTEN:
        nr = 1
        while True:
            data = haal(soort, nr)
            for w in data["data"]:
                if w.get("status") == VAN_KRACHT and WIJZIGING not in (w.get("title") or ""):
                    uit[w["id"]] = re.sub(r"\s+", " ", w["title"]).strip()
            if not data.get("hasNextPage"):
                break
            nr += 1
    if len(uit) < MINSTENS:
        raise RuntimeError(f"Al Meezan: maar {len(uit)} geldende wetten in de lijst (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van jaar en nummer (oudste eerst; de titel geeft het nummer)."""
    def sleutel(i: str) -> tuple:
        m = re.search(r"(\d+)\D+?(?:لسنة|لـسـنـة)\s*(\d{4})", TITELS.get(i, ""))
        return (int(m[2]), int(m[1]), i) if m else (9999, 0, i)

    lijst = wetten()
    return sorted(lijst, key=sleutel)
