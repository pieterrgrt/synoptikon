"""GE: de lijst van geldende wetten (*კანონი*) uit de zoekfunctie van Matsne (matsne.gov.ge).

`GET https://matsne.gov.ge/ka/document/search` met `group=1000003` (documentsoort *კანონი*, wet), `status=active`
(*მოქმედი*), `type=main` (alleen de geconsolideerde hoofdtekst) en `limit=100` (het maximum), gepagineerd met `page`.
Elk resultaat is een blok `document-search-result-item` met de link `/ka/document/view/<id>`; die id gebruikt
`matsne.py` ook. Op 02-01-2027 gaf dit 507 wetten in 6 pagina's, waaronder de Constitutie (30346), het Burgerlijk
Wetboek (31702), het Burgerlijk Proceswetboek (29962), het Strafwetboek (16426) en het Algemeen Administratief
Wetboek (16270). De volgorde is vast (`sort=signingDate_asc`).

robots.txt: Crawl-delay 10 (afgedwongen per host in `http.py`); `/search/` is uitgesloten, dit pad
(`/ka/document/search`) niet. Lijsten als `/ka/document/all` zitten achter een WAF ("Access Denied"); die omzeilen we niet.
"""
from __future__ import annotations

import re

from .http import client

URL = "https://matsne.gov.ge/ka/document/search"
PER_PAGINA = 100
MAX_PAGINAS = 20  # vangnet: 507 wetten zijn 6 pagina's
_BLOK = 'document-search-result-item"'
_ID = re.compile(r"/ka/document/view/(\d+)")


def lees_pagina(html: str) -> list[str]:
    """De document-id's van één resultaatpagina, in de volgorde van de pagina."""
    return list(dict.fromkeys(m[1] for blok in html.split(_BLOK)[1:] if (m := _ID.search(blok))))


def geldende_wetten(haal=None) -> set[str]:
    """De id's van alle geldende wetten; `haal(pagina) -> str` (1-gebaseerd) is er voor tests."""
    uit: set[str] = set()
    with client(timeout=120.0) as c:
        for pagina in range(1, MAX_PAGINAS + 1):
            if haal is not None:
                tekst = haal(pagina)
            else:
                r = c.get(URL, params={"group": "1000003", "status": "active", "type": "main",
                                       "limit": str(PER_PAGINA), "sort": "signingDate_asc", "page": str(pagina)})
                r.raise_for_status()
                tekst = r.text
            ids = lees_pagina(tekst)
            nieuw = set(ids) - uit
            uit |= nieuw
            if len(ids) < PER_PAGINA or not nieuw:
                break
    return uit
