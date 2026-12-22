"""JE: de lijst van geldende Jersey Laws (L_) uit de zoek-API van jerseylaw.je.

De zoekfunctie van de site draait op SharePoint Search: `GET /_api/search/query` met
`querytext='(*)'`, `sourceid` van de bibliotheek Current Laws en `TrimDuplicates=false`
levert alle items van `/laws/current/Pages/` (Laws `L_…`, Orders `RO_…` en Orders in
Council `OinC_…`), gesorteerd op titel en gepagineerd met `RowLimit` en `startrow`.
Alleen de Laws (`L_<nummer>_<jaar>.aspx`) tellen mee; de Orders en Orders in Council
hebben een eigen nummering en blijven buiten het wettenregister. Per pagina geeft
`TotalRows` het totaal; we lopen door zolang er rijen terugkomen en `startrow` onder
`TotalRows` blijft (22-12-2026: 1381 items, 466 Laws).

robots.txt van www.jerseylaw.je sluit `/_api/` niet uit (22-12-2026). De Current Laws
vallen onder de Open States Assembly Licence (OSAL-J) v1; de copyrightpagina vraagt voor
een HTTP-API of bulkgebruik om een e-mail aan programmedirector@jerseylaw.je in plaats van
het scrapen van de zoekpagina's. Daarom gebruiken we deze bestaande metadata-query alleen
voor de lijst en halen we alleen de kernwetten op.
"""
from __future__ import annotations

import re

from .http import client

ZOEK = "https://www.jerseylaw.je/_api/search/query"
SOURCEID = "f997ead1-6c8f-481d-b68d-cdbe27a35b1b"
_ID = re.compile(r"/Pages/(L_\d+[A-Za-z]*_\d{4})\.aspx(?:[?#]|$)", re.I)


def _haal(startrow: int, per_pagina: int):
    params = {
        "querytext": "'(*)'",
        "querytemplatepropertiesurl": "'spfile://webroot/queryparametertemplate.xml'",
        "sourceid": f"'{SOURCEID}'",
        "RowLimit": str(per_pagina),
        "startrow": str(startrow),
        "TrimDuplicates": "false",
        "sortlist": "'Title:ascending'",
    }
    with client(timeout=120.0) as c:
        r = c.get(ZOEK, params=params, headers={"accept": "application/json;odata=verbose"})
        r.raise_for_status()
        return r.json()


def _verwerk(data: dict) -> tuple[set[str], int, int]:
    """(L_-ids, TotalRows, aantal rijen) uit één zoekantwoord."""
    rr = data["d"]["query"]["PrimaryQueryResult"]["RelevantResults"]
    tabel = rr.get("Table") or {}
    rows = (tabel.get("Rows") or {}).get("results") or []
    uit: set[str] = set()
    for rij in rows:
        cellen = {c.get("Key"): c.get("Value") for c in rij.get("Cells", {}).get("results", [])}
        m = _ID.search(cellen.get("Path") or "")
        if m:
            uit.add(m.group(1))
    return uit, int(rr.get("TotalRows") or 0), len(rows)


def geldende_wetten(haal=None, per_pagina: int = 200) -> set[str]:
    """De `L_…`-ids van alle geldende Jersey Laws; `haal(startrow) -> dict` is er voor tests."""
    uit: set[str] = set()
    start = 0
    while True:
        data = haal(start) if haal is not None else _haal(start, per_pagina)
        ids, totaal, aantal = _verwerk(data)
        uit |= ids
        if not aantal:
            break
        start += aantal
        if start >= totaal or aantal < per_pagina or start > 100000:
            break
    return uit
