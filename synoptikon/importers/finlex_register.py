"""FI: de lijst van geldende wetten (*laki*) uit de open API van Finlex.

`GET https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute-consolidated` geeft de geconsolideerde
instrumenten als Akoma Ntoso-metadata, hooguit 10 per verzoek (`limit`). Met `typeStatute=act` blijven de wetten
over (zonder *asetus*, besluiten en verdragen) en `finlex:isInForce` zegt of de wet geldt. Paginering: `lastSeen` is
het pad (`/akn/fi/act/statute-consolidated/{jaar}/{nr}`) van het laatste item van de vorige pagina en dat item komt
als eerste terug. De volgorde is vast. Geverifieerd op 01-01-2027; opendata.finlex.fi heeft geen robots.txt (404) en
de data zijn CC BY 4.0.

De pauze tussen verzoeken regelt `http.client` per host.

De sleutel is `{jaar}/{nr}` van de oorspronkelijke wet, zoals `finlex.py` hem gebruikt.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from .http import client

URL = "https://opendata.finlex.fi/finlex/avoindata/v1/akn/fi/act/statute-consolidated"
PER_PAGINA = 10
_AKN = "{http://docs.oasis-open.org/legaldocml/ns/akn/3.0}"
_FINLEX = "{http://data.finlex.fi/schema/finlex}"
_URI = re.compile(r"/statute-consolidated/(\d{4})/(\d+)$")


def lees_pagina(xml: str) -> list[tuple[str, bool]]:
    """(`jaar/nr`, geldend) per wet in één pagina van de lijst."""
    uit: list[tuple[str, bool]] = []
    for akn in ET.fromstring(xml).iter(f"{_AKN}akomaNtoso"):
        uri = akn.find(f".//{_AKN}FRBRWork/{_AKN}FRBRuri")
        m = _URI.search(uri.get("value", "")) if uri is not None else None
        if not m:
            continue
        geldt = akn.find(f".//{_FINLEX}isInForce")
        uit.append((f"{m.group(1)}/{m.group(2)}", geldt is not None and geldt.get("value") == "true"))
    return uit


def geldende_wetten(haal=None) -> set[str]:
    """De sleutels van alle geldende wetten; `haal(lastSeen | None) -> str` is er voor tests."""
    uit: set[str] = set()
    laatste: str | None = None
    while True:
        if haal is not None:
            tekst = haal(laatste)
        else:
            params = {"limit": str(PER_PAGINA), "typeStatute": "act", "langAndVersion": "fin@"}
            if laatste:
                params["lastSeen"] = laatste
            with client() as c:
                r = c.get(URL, params=params)
                r.raise_for_status()
                tekst = r.text
        rijen = lees_pagina(tekst)
        nieuw = [s for s, _ in rijen if f"/akn/fi/act/statute-consolidated/{s}" != laatste]
        if not nieuw:
            break
        uit.update(s for s, geldt in rijen if geldt)
        laatste = f"/akn/fi/act/statute-consolidated/{rijen[-1][0]}"
        if len(rijen) < PER_PAGINA:
            break
    return uit
