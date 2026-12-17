"""PL: de lijst van geldende ustawy in de Dziennik Ustaw uit de ELI-API van de Sejm.

`GET https://api.sejm.gov.pl/eli/acts/search?publisher=DU&type=Ustawa&inForce=1&limit={limit}&offset={n}`
geeft JSON met `items` en `totalCount`. Alleen statussen `obowiązujący` en `akt posiada tekst jednolity` tellen
mee; wijzigingswetten (`o zmianie`, `zmieniając`) en ratificatiewetten (`o ratyfikacji`) vallen weg, want dat zijn
geen zelfstandige wetten om te vergelijken. robots.txt van api.sejm.gov.pl: `Allow: /` (nagekeken 17-12-2026).
"""
from __future__ import annotations

import re
import time

from .http import client

URL = "https://api.sejm.gov.pl/eli/acts/search"
STATUSSEN = {"obowiązujący", "akt posiada tekst jednolity"}
_GEEN = re.compile(r"o zmianie|zmieniając|o ratyfikacji", re.I)


def geldende_ustawy(haal=None, limit: int = 500) -> set[str]:
    """De ELI's (vorm `DU/1964/93`) van alle geldende ustawy; `haal(offset) -> dict` is er voor tests."""
    uit: set[str] = set()
    offset = 0
    eerste = True
    while True:
        if not eerste and haal is None:
            time.sleep(1)
        if haal is not None:
            data = haal(offset)
        else:
            with client() as c:
                r = c.get(URL, params={
                    "publisher": "DU",
                    "type": "Ustawa",
                    "inForce": "1",
                    "limit": str(limit),
                    "offset": str(offset),
                })
                r.raise_for_status()
                data = r.json()
        items = data.get("items") or []
        for item in items:
            if item.get("status") in STATUSSEN and not _GEEN.search(item.get("title") or ""):
                uit.add(item["ELI"])
        offset += limit
        if len(items) < limit or offset >= (data.get("totalCount") or 0):
            break
        eerste = False
    return uit
