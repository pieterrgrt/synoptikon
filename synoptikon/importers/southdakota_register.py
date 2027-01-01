"""US-SD: de lijst van alle hoofdstukken van de South Dakota Codified Laws (#538), in de vorm van het `wet_id` van `us_staten` (`SD:57A-2`).

De wetgever noemt in de sitemap van de statuten (`sdlegislature.gov/Statutes.xml`, in robots.txt aangewezen, twee delen) elke
title, elk hoofdstuk en elke section met een eigen pagina; hoofdstukken hebben de vorm `<title>-<hoofdstuk>` (`57A-2`, `1-1A`) en
de sitemap geeft bij elk de kop. De lijst kost twee verzoeken, samen ongeveer 25 MB; dat bestand wordt in stukken gelezen en niet
in het geheugen gehouden. De teksten zelf (één verzoek per hoofdstuk) komen in de nachtronde.

De sitemap stopt bij 50.000 adressen; de statuten staan er helemaal in (title 1 tot en met 62 is de laatste title van de code,
nagelezen op 01-01-2027). Een hoofdstuk zonder nummer in de vorm van `us_staten` (`23A-A`) telt niet mee. Een hoofdstuk zonder tekst
(opgeheven) legt de nachtronde vast als zonder tekst; de dekking telt het dan niet meer mee.

robots.txt van sdlegislature.gov sluit alleen `/pdfviewer` en een paar logo's uit (nagelezen op 01-01-2027); `/api/Statutes/` en de
sitemap zijn dus toegestaan, zonder Crawl-delay. Verzoeken gaan met de standaardpauze van een seconde per host. Een lijst die
onverwacht kort is, geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable, Iterable

from .http import client

SITEMAPS = ("https://sdlegislature.gov/Statutes.1.xml", "https://sdlegislature.gov/Statutes.2.xml")
MINSTENS = 1800  # stand van 01-01-2027: 2.212 hoofdstukken in 71 titels (#538)
_HOOFDSTUK = re.compile(
    r'<loc>https://sdlegislature\.gov/Statutes/(\d+[A-Z]?-\d+[A-Z]?)</loc>.{0,600}?name="description" value="([^"]*)"', re.S)
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `hoofdstukken`


def _uit_stukken(stukken: Iterable[str]) -> dict[str, str]:
    """wet_id → kop uit stukken van de sitemap; een adres dat over een grens valt, wordt bij het volgende stuk gevonden."""
    uit: dict[str, str] = {}
    rest = ""
    for stuk in stukken:
        tekst = rest + stuk
        eind = 0
        for m in _HOOFDSTUK.finditer(tekst):
            uit[f"SD:{m[1]}"] = f"SDCL {m[1]}: {html.unescape(m[2]).strip()}".rstrip(": ")
            eind = m.end()
        rest = tekst[max(eind, len(tekst) - 1000):]
    return uit


def hoofdstukken(haal: Callable[[str], Iterable[str]] | None = None) -> dict[str, str]:
    """wet_id → titel van alle hoofdstukken; `haal` (`url → stukken tekst`) is er voor tests."""
    uit: dict[str, str] = {}
    with client(timeout=300.0) as c:
        def net(url: str) -> Iterable[str]:
            with c.stream("GET", url) as r:
                r.raise_for_status()
                yield from r.iter_text()

        haal = haal or net
        for url in SITEMAPS:
            uit |= _uit_stukken(haal(url))
    if len(uit) < MINSTENS:
        raise RuntimeError(f"South Dakota Codified Laws: maar {len(uit)} hoofdstukken in de sitemap (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    m = re.fullmatch(r"(\d+)([A-Z]?)-(\d+)([A-Z]?)", wet_id.removeprefix("SD:"))
    return (int(m[1]), m[2], int(m[3]), m[4]) if m else (0, wet_id, 0, "")


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, per title op volgorde van hoofdstuk."""
    return sorted(hoofdstukken(), key=_sleutel)
