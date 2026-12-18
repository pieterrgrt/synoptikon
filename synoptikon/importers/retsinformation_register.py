"""DK: de lijst van geldende love (LOV) en lovbekendtgørelser (LBK) uit de zoek-API van Retsinformation.

`GET https://www.retsinformation.dk/api/documentsearch?dt=10&dt=30&h=false&ps=100&page={n}` geeft JSON met
`documents`, `pageCount` en `resultCount`. Documenttype 10 is Lov (LOV) en 30 is Lovbekendtgørelse (LBK);
`h=false` laat historische documenten weg ("Historisk fravalgt"), zodat per wet alleen de geldende LOV of de
laatste LBK overblijft. Wijzigingswetten (documenttype 20) vallen buiten de filter en hebben code LOVC.

`retsinfoLink` is de ELI van het document (`/eli/{reeks}/{jaar}/{nr}`, meestal `lta`, soms `ltb` of `retsinfo` voor
oude akten); het wet_id dat de importer opslaat, is dezelfde vorm zonder `/eli/`: `lta/{jaar}/{nr}`, precies zoals
in `register_europa.py` en `retsinformation.py`.
robots.txt van www.retsinformation.dk bevat alleen een Sitemap-regel (nagemeten 17-12-2026); de voorwaarden op
https://www.retsinformation.dk/api geven gratis, onbeperkte brugsret (open data); één verzoek per seconde via de
gedeelde http-client.
"""
from __future__ import annotations

import re

from .http import client

URL = "https://www.retsinformation.dk/api/documentsearch"
SOORTEN = {"LBK", "LBKH", "LOV", "LOVH"}  # Lov en Lovbekendtgørelse; LOVC is een wijzigingswet
PAGINA = 100
_ELI = re.compile(r"^/eli/([a-z]+/\d{4}/\d+)$")


def _wet_id(doc: dict) -> str | None:
    link = doc.get("retsinfoLink") or ""
    m = _ELI.match(link)
    return m.group(1) if m else None


def _geldt(doc: dict) -> str | None:
    if doc.get("isHistoryFlag"):
        return None
    if (doc.get("documentTypeEliCode") or "").upper() not in SOORTEN:
        return None
    return _wet_id(doc)


def geldende_love(haal=None, pagina: int = PAGINA) -> set[str]:
    """De wet_id's van alle geldende love en lovbekendtgørelser; `haal(page) -> dict` is er voor tests."""
    uit: set[str] = set()

    def verwerk(data: dict) -> list[dict]:
        docs = data.get("documents") or []
        for doc in docs:
            if (wid := _geldt(doc)) is not None:
                uit.add(wid)
        return docs

    page = 0
    if haal is not None:
        while True:
            data = haal(page)
            docs = verwerk(data)
            page += 1
            if not docs or page >= int(data.get("pageCount") or 0):
                break
        return uit

    with client(timeout=60.0) as c:
        while True:
            r = c.get(URL, params=[("dt", "10"), ("dt", "30"), ("h", "false"), ("ps", str(pagina)), ("page", str(page))])
            r.raise_for_status()
            data = r.json()
            docs = verwerk(data)
            page += 1
            if not docs or page >= int(data.get("pageCount") or 0):
                break
    return uit
