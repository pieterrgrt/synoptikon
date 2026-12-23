"""RO: de lijst van geldende legi, coduri en de Constituție uit de zoekdienst van het Portal Legislativ.

De zoekdienst op `https://legislatie.just.ro/Public/RezultateCautare` geeft HTML-pagina's met per treffer een
link `/Public/DetaliiDocument/{documentnummer}` en de mededeling `ACT ABROGAT` als het act intussen is
ingetrokken. We halen per documenttype de pagina's op met `rezultatePerPagina=5` (50 treffers per pagina, het
maximum van het portaal) en houden de id's over zonder `ACT ABROGAT`. Geeft het portaal voor een pagina een
serverfout (17-12-2026 gebeurde dat bijvoorbeeld op `tipdoc=1&page=15&rezultatePerPagina=5`), dan halen we het
zelfde bereik in stukken van 10 op; een stuk dat blijft falen slaan we over.

Onder "legi" vallen hier de documenttypen LEGE (1), CONSTITUȚIE (22) en de CODUL…-typen (`SOORTEN`). Decrete-lege,
ordonanțe, proiecte en overige documenttypen blijven erbuiten.

Sinds december 2026 zit het portaal achter Cloudflare en weigert het geautomatiseerde verzoeken; `robots.txt`
geeft `Content-Signal: search=yes,ai-train=no,use=reference` (23-12-2026, #373). Geen omweg. De voorwaarden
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
_KLEIN = 10
_PER_CODE = {10: "1", 20: "2", 30: "3", 40: "4", 50: "5"}  # het portaal kent 1..5 toe aan 10..50 treffers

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


def _pagina(tip: str, pagina: int, c, per_pagina: int = PER_PAGINA) -> str | None:
    r = c.get(URL, params={"page": str(pagina), "tipdoc": tip, "rezultatePerPagina": _PER_CODE[per_pagina]})
    if r.status_code >= 500:
        return None
    r.raise_for_status()
    return r.text


def _voeg_toe(uit: set[str], stukken: list[str]) -> None:
    for stuk in stukken:
        if _ABROGAT.search(stuk):
            continue
        m = _ID.search(stuk)
        if m:
            uit.add(m.group(1))


def _laatste_pagina(html: str) -> int | None:
    nummers = [int(n) for n in re.findall(r"RezultateCautare\?page=(\d+)", html)]
    return max(nummers) if nummers else None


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
            laatste: int | None = None
            while True:
                html = _pagina(tip, pagina, c)
                if html is None:
                    if laatste is None:
                        # Zonder bekende laatste pagina zou doorbladeren bij een storing nooit stoppen.
                        raise RuntimeError(f"legislatie.just.ro: serverfout op documenttype {tip}, pagina {pagina}")
                    begin = (pagina - 1) * PER_PAGINA
                    for klein in range(begin // _KLEIN + 1, begin // _KLEIN + PER_PAGINA // _KLEIN + 1):
                        deel = _pagina(tip, klein, c, _KLEIN)
                        if deel is not None:
                            _voeg_toe(uit, _stukken(deel))
                    if pagina >= laatste:
                        break
                    pagina += 1
                    continue
                stukken = _stukken(html)
                if laatste is None:
                    laatste = _laatste_pagina(html)
                if not stukken:
                    break
                _voeg_toe(uit, stukken)
                if len(stukken) < PER_PAGINA or (laatste is not None and pagina >= laatste):
                    break
                pagina += 1
    return uit
