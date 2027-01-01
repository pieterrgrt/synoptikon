"""US-PA: de lijst van alle titles van de Pennsylvania Consolidated Statutes (#537), in de vorm van het `wet_id` van `palegis` (`18`).

Eén verzoek: de inhoudsopgave (`palegis.us/statutes/consolidated`) noemt per title het nummer en de naam, met een link naar de HTML.
De teksten zelf (één verzoek per title) komen in de nachtronde.

Een deel van de titles bestaat alleen in naam, zoals Title 6 (Bailees and Factors): de stof staat daar nog in losse wetten. Zo'n title
legt de nachtronde vast als zonder tekst; de dekking telt hem dan niet meer mee. De Consolidated Statutes zijn dus niet het hele recht
van Pennsylvania: de niet-gecodificeerde wetten (Unconsolidated Statutes) en de grondwet (`ttl=0`) tellen hier niet mee.

robots.txt van www.palegis.us sluit `/cfdocs/` en `/legislation/bills/` uit, niet `/statutes/`; de Crawl-delay van 5 seconden van
22-12-2026 staat er op 01-01-2027 niet meer in, maar wij houden hem aan (`http.HOST_TUSSENTIJD`). Een lijst die onverwacht kort is,
geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable

from .http import client

TOC = "https://www.palegis.us/statutes/consolidated"
MINSTENS = 60  # stand van 01-01-2027: 74 titles (#537)
_TITLE = re.compile(r'Title\s+(\d{1,2}):\s*<a href="[^"]*txtType=HTM&(?:amp;)?ttl=(\d{2})"[^>]*>([^<]+)</a>')
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `titles`


def titles(haal: Callable[[str], str] | None = None) -> dict[str, str]:
    """wet_id → titel van alle titles; `haal` (`url → html`) is er voor tests."""
    def net(url: str) -> str:
        with client(timeout=60.0) as c:
            r = c.get(url, follow_redirects=True)
            r.raise_for_status()
            return r.text

    uit = {}
    for nr, ttl, naam in _TITLE.findall((haal or net)(TOC)):
        if int(nr) == int(ttl):
            uit[str(int(nr))] = f"Pennsylvania Consolidated Statutes, Title {int(nr)}: {' '.join(html.unescape(naam).split())}"
    if len(uit) < MINSTENS:
        raise RuntimeError(f"Pennsylvania Consolidated Statutes: maar {len(uit)} titles in de inhoudsopgave (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van title."""
    return sorted(titles(), key=int)
