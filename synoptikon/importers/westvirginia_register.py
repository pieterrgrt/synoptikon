"""US-WV: de lijst van alle articles van de West Virginia Code (#565), in de vorm van het `wet_id` van `us_staten` (`WV:46-2`, `WV:46A-6`).

De sitemap van code.wvlegislature.gov noemt één pagina per hoofdstuk (`/46/`), per article (`/46-2/`) en per section (`/46-2-201/`).
Eén verzoek levert dus de hele lijst; de articles zijn de eenheden, want het pdf van een heel hoofdstuk is voor de grootste
hoofdstukken te zwaar voor de server (`/pdf/1/` en `/pdf/11/` gaven op 02-01-2027 een 500). De teksten zelf (één pdf per article)
komen in de nachtronde. Een article zonder sections legt de nachtronde vast als zonder tekst; de dekking telt het dan niet meer mee.

robots.txt van code.wvlegislature.gov sluit alleen /wp-admin/ uit en noemt geen Crawl-delay (nagelezen op 02-01-2027). Verzoeken gaan
met de standaardpauze van een seconde per host. Een lijst die onverwacht kort is, geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import re
from collections.abc import Callable

from .http import client

SITEMAP = "https://code.wvlegislature.gov/sitemap.xml"
MINSTENS = 2000  # stand van 02-01-2027: 2.355 articles in 139 hoofdstukken (#565)
_ARTICLE = re.compile(r"<loc>https://code\.wvlegislature\.gov/(\d+[A-Z]?)-(\d+[A-Z]?)/?</loc>")
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `articles`


def articles(haal: Callable[[str], str] | None = None) -> dict[str, str]:
    """wet_id → titel van alle articles; `haal` (`url → tekst`) is er voor tests."""
    if haal is None:
        with client(timeout=120.0) as c:
            r = c.get(SITEMAP, follow_redirects=True)
            r.raise_for_status()
            tekst = r.text
    else:
        tekst = haal(SITEMAP)
    uit = {f"WV:{h}-{a}": f"West Virginia Code chapter {h}, article {a}" for h, a in _ARTICLE.findall(tekst)}
    if len(uit) < MINSTENS:
        raise RuntimeError(f"West Virginia Code: maar {len(uit)} articles in de sitemap (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    m = re.fullmatch(r"(\d+)([A-Z]?)-(\d+)([A-Z]?)", wet_id.removeprefix("WV:"))
    return (0, int(m[1]), m[2], int(m[3]), m[4]) if m else (1, 0, wet_id, 0, "")


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van nummer."""
    return sorted(articles(), key=_sleutel)
