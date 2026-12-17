"""AU: de lijst van geldende principal Acts uit het Federal Register of Legislation.

`GET https://api.prod.legislation.gov.au/v1/titles` met `$filter=collection eq 'Act'` en `$top`/`$skip`.
Filteren op `status` of `isInForce` geeft een serverfout (17-12-2026), dus we halen alle Acts op en houden
degene over met `status == "InForce"` en `isPrincipal is True`. Sorteren op `id`: zonder `$orderby` wisselt de
volgorde tussen verzoeken en overlappen de pagina's (duizenden dubbele en ontbrekende rijen).
"""
from __future__ import annotations

import time

from .http import client

URL = "https://api.prod.legislation.gov.au/v1/titles"
FILTER = "collection eq 'Act'"
SELECT = "id,status,isPrincipal"


def geldende_acts(haal=None, top: int = 500) -> set[str]:
    """De id's van alle geldende principal Acts; `haal(skip) -> dict` is er voor tests."""
    uit: set[str] = set()
    skip = 0
    eerste = True
    while True:
        if not eerste and haal is None:
            time.sleep(1)
        if haal is not None:
            data = haal(skip)
        else:
            with client() as c:
                r = c.get(URL, params={
                    "$filter": FILTER,
                    "$select": SELECT,
                    "$orderby": "id",
                    "$top": str(top),
                    "$skip": str(skip),
                })
                r.raise_for_status()
                data = r.json()
        rijen = data.get("value", []) if isinstance(data, dict) else data
        for rij in rijen:
            if rij.get("status") == "InForce" and rij.get("isPrincipal") is True:
                uit.add(rij["id"])
        if len(rijen) < top:
            break
        skip += top
        eerste = False
    return uit
