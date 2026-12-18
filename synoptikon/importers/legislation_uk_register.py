"""EN, SC en GB-NIR: de lijsten van legislation.gov.uk als Atom-feeds.

`/ukpga/data.feed`, `/asp/data.feed`, `/nia/data.feed` en `/nisi/data.feed` geven per pagina twintig items; de
volgende pagina staat in `<link rel="next">`. De id van een item (`http://www.legislation.gov.uk/id/ukpga/1979/54`)
heeft dezelfde vorm als de `wet_id` van `legislation_uk.py`, zodat een ingelezen wet meetelt.

robots.txt van www.legislation.gov.uk zegt `Crawl-delay: 5` en sluit alleen `*/data.pdf`, `*/data.docx` en
`/defralex` uit (nagekeken 17-12-2026); de vertraging staat in `http.HOST_TUSSENTIJD`. De feed bevat geen
extent- of statusgegevens: of een UK Public General Act voor EN, SC of GB-NIR geldt en of hij nog van kracht is,
valt er niet uit af te leiden. Daarom staan alle items in de lijst en zegt de meting dat in `bron`.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable

from .http import client

FEEDS = {
    "ukpga": "https://www.legislation.gov.uk/ukpga/data.feed",
    "asp": "https://www.legislation.gov.uk/asp/data.feed",
    "nia": "https://www.legislation.gov.uk/nia/data.feed",
    "nisi": "https://www.legislation.gov.uk/nisi/data.feed",
}
SOORTEN = {"EN": ("ukpga",), "SC": ("asp",), "GB-NIR": ("nia", "nisi")}
ATOM = "{http://www.w3.org/2005/Atom}"
_ID_PREFIX = "http://www.legislation.gov.uk/id/"

Haal = Callable[[str], bytes | str]


def parse_feed(data: bytes | str) -> tuple[list[str], str | None]:
    """De wet_id's in één feedpagina en de URL van de volgende pagina (of None)."""
    if isinstance(data, str):
        data = data.encode()
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise ValueError(f"geen geldige Atom-feed: {e}") from None
    if root.tag != ATOM + "feed":
        raise ValueError("geen Atom-feed")
    ids: list[str] = []
    for entry in root.findall(ATOM + "entry"):
        el = entry.find(ATOM + "id")
        ident = (el.text or "").strip() if el is not None else ""
        if not ident:
            continue
        if ident.startswith(_ID_PREFIX):
            ident = ident[len(_ID_PREFIX):]
        ids.append(ident.strip("/"))
    volgende = None
    for link in root.findall(ATOM + "link"):
        if link.get("rel") == "next" and link.get("href"):
            volgende = link.get("href").strip()
            break
    if volgende and volgende.startswith("http://www.legislation.gov.uk/"):
        volgende = "https://" + volgende[len("http://"):]
    return ids, volgende


def _haal(c, url: str) -> bytes:
    r = c.get(url)
    if r.status_code != 200 or not r.content.lstrip().startswith(b"<"):
        raise RuntimeError(f"{url}: geen Atom-feed (HTTP {r.status_code})")
    return r.content


def _paginas(soort: str, haal: Haal | None = None) -> set[str]:
    start = FEEDS[soort]
    if haal is None:
        with client() as c:
            return _loop(start, lambda url: _haal(c, url))
    return _loop(start, haal)


def _loop(start: str, haal: Haal) -> set[str]:
    uit: set[str] = set()
    url: str | None = start
    gezien: set[str] = set()
    while url:
        if url in gezien:
            raise RuntimeError(f"paginering herhaalt {url}")
        gezien.add(url)
        ids, volgende = parse_feed(haal(url))
        uit.update(ids)
        url = volgende
    return uit


def geldende_wetten(stelsel: str, haal: Haal | None = None) -> set[str]:
    """De wet_id's uit de feeds van een stelsel; `haal(url) -> bytes` is er voor tests."""
    uit: set[str] = set()
    for soort in SOORTEN[stelsel]:
        uit |= _paginas(soort, haal)
    return uit
