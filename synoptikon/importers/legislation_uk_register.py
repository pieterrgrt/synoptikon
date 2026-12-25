"""EN, SC en GB-NIR: de lijsten van legislation.gov.uk als Atom-feeds.

`/ukpga/data.feed`, `/asp/data.feed`, `/nia/data.feed` en `/nisi/data.feed` geven met `?results-count=100` honderd
items per pagina (zonder: twintig); de volgende pagina staat in `<link rel="next">`. De id van een item (`http://www.legislation.gov.uk/id/ukpga/1979/54`)
heeft dezelfde vorm als de `wet_id` van `legislation_uk.py`, zodat een ingelezen wet meetelt.

robots.txt van www.legislation.gov.uk zegt `Crawl-delay: 5` en sluit alleen `*/data.pdf`, `*/data.docx` en
`/defralex` uit (nagekeken 17-12-2026); de vertraging staat in `http.HOST_TUSSENTIJD`. De feed bevat geen
extent- of statusgegevens: of een UK Public General Act voor EN, SC of GB-NIR geldt en of hij nog van kracht is,
valt er niet uit af te leiden. Voor SC en GB-NIR staan daarom alle items in de lijst en zegt de meting dat in
`bron`. Voor EN is de lijst afgebakend (`afgebakend`, #371): zonder items die alleen als pdf bestaan (geen
`application/xml`-link als `alternate`) en zonder wat de titelregels van `afbakening` uitsluiten.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Callable

from .afbakening import Selectie, afbaken
from .http import client

PER_PAGINA = 100
FEEDS = {
    "ukpga": f"https://www.legislation.gov.uk/ukpga/data.feed?results-count={PER_PAGINA}",
    "asp": f"https://www.legislation.gov.uk/asp/data.feed?results-count={PER_PAGINA}",
    "nia": f"https://www.legislation.gov.uk/nia/data.feed?results-count={PER_PAGINA}",
    "nisi": f"https://www.legislation.gov.uk/nisi/data.feed?results-count={PER_PAGINA}",
}
SOORTEN = {"EN": ("ukpga",), "SC": ("asp",), "GB-NIR": ("nia", "nisi")}
ATOM = "{http://www.w3.org/2005/Atom}"
_INGETROKKEN = re.compile(r"\((?:repealed|revoked)\)", re.I)
_ID_PREFIX = "http://www.legislation.gov.uk/id/"

Haal = Callable[[str], bytes | str]


def parse_feed(data: bytes | str) -> tuple[dict[str, tuple[str, bool]], str | None]:
    """wet_id → (titel, heeft XML-tekst) voor één feedpagina, en de URL van de volgende pagina (of None)."""
    if isinstance(data, str):
        data = data.encode()
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise ValueError(f"geen geldige Atom-feed: {e}") from None
    if root.tag != ATOM + "feed":
        raise ValueError("geen Atom-feed")
    items: dict[str, tuple[str, bool]] = {}
    for entry in root.findall(ATOM + "entry"):
        el = entry.find(ATOM + "id")
        ident = (el.text or "").strip() if el is not None else ""
        if not ident:
            continue
        if ident.startswith(_ID_PREFIX):
            ident = ident[len(_ID_PREFIX):]
        xml = any(k.get("rel") == "alternate" and k.get("type") == "application/xml" for k in entry.findall(ATOM + "link"))
        items[ident.strip("/")] = ((entry.findtext(ATOM + "title") or "").strip(), xml)
    volgende = None
    for link in root.findall(ATOM + "link"):
        if link.get("rel") == "next" and link.get("href"):
            volgende = link.get("href").strip()
            break
    if volgende and volgende.startswith("http://www.legislation.gov.uk/"):
        volgende = "https://" + volgende[len("http://"):]
    return items, volgende


def _haal(c, url: str) -> bytes:
    r = c.get(url)
    if r.status_code != 200 or not r.content.lstrip().startswith(b"<"):
        raise RuntimeError(f"{url}: geen Atom-feed (HTTP {r.status_code})")
    return r.content


def _paginas(soort: str, haal: Haal | None = None) -> dict[str, tuple[str, bool]]:
    start = FEEDS[soort]
    if haal is None:
        with client() as c:
            return _loop(start, lambda url: _haal(c, url))
    return _loop(start, haal)


def _loop(start: str, haal: Haal) -> dict[str, tuple[str, bool]]:
    uit: dict[str, tuple[str, bool]] = {}
    url: str | None = start
    gezien: set[str] = set()
    while url:
        if url in gezien:
            raise RuntimeError(f"paginering herhaalt {url}")
        gezien.add(url)
        items, volgende = parse_feed(haal(url))
        uit.update(items)
        url = volgende
    return uit


def geldende_wetten(stelsel: str, haal: Haal | None = None) -> set[str]:
    """De wet_id's uit de feeds van een stelsel; `haal(url) -> bytes` is er voor tests."""
    uit: set[str] = set()
    for soort in SOORTEN[stelsel]:
        uit.update(_paginas(soort, haal))
    return uit


def aan_te_vullen(stelsel: str, haal: Haal | None = None) -> list[str]:
    """SC en GB-NIR: wat `bijwerken` ophaalt, de nieuwste eerst. Zonder wetten die volgens de titel zijn ingetrokken en
    zonder wetten die alleen als pdf bestaan; de lijst waartegen gemeten wordt (`geldende_wetten`) verandert niet."""
    items = {i: w for soort in SOORTEN[stelsel] for i, w in _paginas(soort, haal).items()}
    return sorted((i for i, (titel, xml) in items.items() if xml and not _INGETROKKEN.search(titel)),
                  key=lambda i: (*map(int, i.split("/")[1:]), i), reverse=True)


def afgebakend(haal: Haal | None = None) -> Selectie:
    """EN: wat meetelt voor meting en aanvullen (#371)."""
    items = _paginas("ukpga", haal)
    uit = afbaken("EN", {i: (titel, None) for i, (titel, xml) in items.items() if xml})
    if alleen_pdf := sum(not xml for _, xml in items.values()):
        uit.redenen["geen XML-tekst (alleen pdf)"] = alleen_pdf
    return uit
