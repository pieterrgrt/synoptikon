"""RO: de lijst van geldende legi, coduri en de Constituție uit de zoekdienst van het Portal Legislativ.

De zoekdienst op `https://legislatie.just.ro/Public/RezultateCautare` geeft HTML-pagina's met per treffer een
link `/Public/DetaliiDocument/{documentnummer}` en de mededeling `ACT ABROGAT` als het act intussen is
ingetrokken. We halen per documenttype de pagina's op met `rezultatePerPagina=5` (50 treffers per pagina, het
maximum van het portaal) en houden de id's over zonder `ACT ABROGAT`.

Onder "legi" vallen hier de documenttypen LEGE (1), CONSTITUȚIE (22) en de CODUL…-typen (`SOORTEN`). Decrete-lege,
ordonanțe, proiecte en overige documenttypen blijven erbuiten.

`robots.txt` bestaat niet op legislatie.just.ro (het verzoek verwijst naar `/Error`, 17-12-2026). De voorwaarden
(`/Public/Termeni`, nagekeken 17-12-2026) zeggen dat wetsteksten geen auteursrechtelijke bescherming hebben
(Legea nr. 8/1996) en dat hergebruik van de teksten binnen de grenzen van het portaal is toegestaan; de
geconsolideerde versies zijn niet officieel. De webservice `FreeWebService` (`/apiws/FreeWebService.svc`) gaf op
17-12-2026 een `ServiceActivationException` (HTTP 500) en is dus niet bruikbaar.
"""
from __future__ import annotations

import re

from .http import client

URL = "https://legislatie.just.ro/Public/RezultateCautare"
PER_PAGINA = 50
_REZULTATE_PER_PAGINA = "5"  # het portaal kent 1..5 toe aan 10..50 treffers per pagina

# Documenttypen van het portaal die als wet tellen: LEGE, de Constituție en de CODUL…-typen.
SOORTEN: dict[str, str] = {
    "1": "LEGE",
    "22": "CONSTITUȚIE",
    "57": "CODUL DE ETICĂ",
    "72": "CODUL LSA",
    "85": "CODUL CIVIL",
    "86": "CODUL DE PROCEDURĂ CIVILĂ",
    "87": "CODUL COMERCIAL",
    "88": "CODUL AERIAN",
    "89": "CODUL FAMILIEI",
    "90": "CODUL PENAL",
    "91": "CODUL DE PROCEDURĂ PENALĂ",
    "92": "CODUL MUNCII",
    "93": "CODUL FISCAL",
    "94": "CODUL SILVIC",
    "95": "CODUL DE PROCEDURĂ FISCALĂ",
    "96": "CODUL VAMAL",
    "100": "CODUL MODU",
    "104": "CODUL CONSUMULUI",
    "117": "CODUL DE BUNE PRACTICI ÎN FERMĂ",
    "121": "CODUL NAVĂ",
    "126": "CODUL OSV",
    "130": "CODUL INF",
    "132": "CODUL ISPS",
    "138": "CODUL EUROPEAN DE SECURITATE SOCIALĂ",
    "141": "CODUL STUDIILOR UNIVERSITARE",
}

_ITEM = '<div class="search_result_item">'
_ID = re.compile(r"/Public/DetaliiDocument/(\d+)")
_ABROGAT = re.compile(r"<p>\s*ACT ABROGAT[^<]*</p>")


def _stukken(html: str) -> list[str]:
    return [deel.split("<hr", 1)[0] for deel in html.split(_ITEM)[1:]]


def _pagina(tip: str, pagina: int, c) -> str:
    r = c.get(URL, params={"page": str(pagina), "tipdoc": tip, "rezultatePerPagina": _REZULTATE_PER_PAGINA})
    r.raise_for_status()
    return r.text


def _voeg_toe(uit: set[str], stukken: list[str]) -> None:
    for stuk in stukken:
        if _ABROGAT.search(stuk):
            continue
        m = _ID.search(stuk)
        if m:
            uit.add(m.group(1))


def geldende_legi(haal=None, per_pagina: int = PER_PAGINA, soorten: dict[str, str] | None = None) -> set[str]:
    """De documentnummers van de geldende legi; `haal(tip, pagina) -> html` is er voor tests."""
    uit: set[str] = set()
    soorten = SOORTEN if soorten is None else soorten
    if haal is not None:
        for tip in soorten:
            pagina = 1
            while True:
                stukken = _stukken(haal(tip, pagina))
                if not stukken:
                    break
                _voeg_toe(uit, stukken)
                if len(stukken) < per_pagina:
                    break
                pagina += 1
        return uit
    with client() as c:
        for tip in soorten:
            pagina = 1
            while True:
                stukken = _stukken(_pagina(tip, pagina, c))
                if not stukken:
                    break
                _voeg_toe(uit, stukken)
                if len(stukken) < per_pagina:
                    break
                pagina += 1
    return uit
