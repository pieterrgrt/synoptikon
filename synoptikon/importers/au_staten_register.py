"""AU-QLD, AU-TAS, AU-WA, AU-NT en AU-SA: de lijst van alle geldende Acts (#513), in de vorm van het `wet_id` van de importer.

* AU-QLD en AU-TAS draaien op dezelfde software. De bladerpagina (`/browse/inforce`) haalt haar lijst als JSON op bij
  `/projectdata`; wij stellen dezelfde vraag, met de datum van vandaag. Queensland: `Repealed=N`. Tasmanië laat daarnaast
  wetten weg die alleen andere wetten wijzigen (`Amending<>pure`), zoals de site zelf ook doet.
* AU-WA: `actsif_<letter>.html`, een tabel met de geldende Acts per beginletter.
* AU-NT: één pagina met alle geldende Acts; wat geen Act is (de Administrative Arrangements Order) valt weg.
* AU-SA (#517): de lijst van legislation.sa.gov.au per beginletter, één pagina per letter. Wat `Ceased` is valt weg. Wijzigings- en
  intrekkingswetten (`Statutes Amendment (…) Act`, `… Repeal Act`) hebben geen geldende pdf en blijven buiten de lijst; andere
  wetten zonder pdf (bijv. `… Amendment Act 1889`) legt de nachtronde vast als zonder tekst, en de dekking telt ze dan niet mee.
  Het pad uit de lijst heeft haakjes en spaties; de importer (`legsa`) heeft dat pad nodig, dus het komt in `legsa.PADEN`.
  robots.txt: Crawl-delay 10 (`http.HOST_TUSSENTIJD`), `/legislation/acts/consolidated` is niet uitgesloten.

robots.txt en voorwaarden nagelezen op 01-01-2027: geen van deze adressen is uitgesloten. QLD, TAS en WA geven hun
wetgeving vrij onder CC BY 4.0; het Northern Territory staat publiceren toe onder voorwaarden (zie `legnt`).

Een lijst die onverwacht kort is, geeft een fout: dan houdt de dekking haar oude cijfers in plaats van een te kleine noemer.
"""
from __future__ import annotations

import re
import string
from collections.abc import Callable, Iterable
from datetime import date
from urllib.parse import unquote

from . import legsa
from .http import client

_ENACT = {
    "AU-QLD": ("https://www.legislation.qld.gov.au/projectdata", "OQPC-BrowseDataSource", "Repealed=N AND PrintType=act.reprint"),
    "AU-TAS": ("https://www.legislation.tas.gov.au/projectdata", "EnAct-BrowseDataSource",
               "PrintType=act.reprint AND Repealed<>Y AND Amending<>pure"),
}
SA = ("https://www.legislation.sa.gov.au/legislation/acts/consolidated?collection=sagov~sp-legsa-search"
      "&meta_resourceClass=act&meta_resourceVersionType=consolidated&meta_resourceTitleAZ={letter}")
WA = "https://www.legislation.wa.gov.au/legislation/statutes.nsf/actsif_{letter}.html"
NT = "https://legislation.nt.gov.au/en/LegislationPortal/Acts/By-Title?status=inforce"
PAGINA = 500
# Ruim onder de stand van 01-01-2027 (572, 607, 818 en 385): minder betekent dat de bron of haar opmaak veranderd is.
MINSTENS = {"AU-QLD": 400, "AU-TAS": 400, "AU-WA": 600, "AU-NT": 250, "AU-SA": 700}

_WA_RIJ = re.compile(r"href='law_(a\d+)\.html[^']*'")
_SA_RIJ = re.compile(r'title="https://www\.legislation\.sa\.gov\.au/lz\?path=/c/a/([^"]+)"[^>]*>\s*(.*?)\s*</a>(.*?)</tr>', re.S)
_SA_WIJZIGING = re.compile(r"^(?:the )?statutes amendment\b|\brepeal act\b", re.I)
_NT_RIJ = re.compile(r'href="/en/Legislation/([^"/?#]+)"[^>]*>(.*?)</a>', re.S | re.I)


def _waarde(veld) -> str:
    return str(veld.get("__value__", "")) if isinstance(veld, dict) else str(veld or "")


def _enact(stelsel: str, haal: Callable[[str, dict], dict]) -> set[str]:
    url, bron, filter_ = _ENACT[stelsel]
    uit: set[str] = set()
    for eeuw in ("1", "2"):  # de dienst wil een beperking: het jaartal begint met 1 of met 2
        start = 1
        while True:
            data = haal(url, {
                "ds": bron, "start": start, "count": PAGINA, "sortField": "year", "sortDirection": "asc", "subset": "browse", "collection": "",
                "expression": f"{filter_} AND Year={eeuw}? AND PitValid=@pointInTime({date.today():%Y%m%d}000000)"})
            rijen = data.get("data") or []
            rijen = rijen if isinstance(rijen, list) else [rijen]  # één treffer komt zonder lijst
            uit |= {i for r in rijen if (i := _waarde(r.get("id")))}
            if len(rijen) < PAGINA:
                break
            start += PAGINA
    return uit


def _wa(haal: Callable[[str], str]) -> set[str]:
    return {i for letter in string.ascii_lowercase for i in _WA_RIJ.findall(haal(WA.format(letter=letter)))}


def _nt(haal: Callable[[str], str]) -> set[str]:
    uit = set()
    for slug, titel in _NT_RIJ.findall(haal(NT)):
        if re.search(r"\b(?:act|code)\b", re.sub(r"<[^>]+>", " ", titel), re.I):
            uit.add(slug.lower())
    return uit


def _sa(haal: Callable[[str], str]) -> set[str]:
    uit: set[str] = set()
    for letter in string.ascii_uppercase:
        for pad, titel, rest in _SA_RIJ.findall(haal(SA.format(letter=letter))):
            if "Ceased" in rest or _SA_WIJZIGING.search(unquote(pad)):
                continue
            wet_id = legsa.id_uit_pad(pad)
            legsa.PADEN[wet_id] = pad
            uit.add(wet_id)
    return uit


def geldende_acts(stelsel: str, haal=None) -> set[str]:
    """De id's van alle geldende Acts; `haal` is er voor tests: `(url, params) -> dict` (QLD, TAS) of `(url) -> html`."""
    with client(timeout=120.0) as c:
        def json_op(url: str, params: dict) -> dict:
            r = c.get(url, params=params)
            r.raise_for_status()
            return r.json()

        def html_op(url: str) -> str:
            r = c.get(url)
            r.raise_for_status()
            return r.text

        if stelsel in _ENACT:
            ids = _enact(stelsel, haal or json_op)
        else:
            ids = {"AU-WA": _wa, "AU-NT": _nt, "AU-SA": _sa}[stelsel](haal or html_op)
    if len(ids) < MINSTENS[stelsel]:
        raise RuntimeError(f"{stelsel}: de lijst van geldende Acts telt er maar {len(ids)} (verwacht minstens {MINSTENS[stelsel]})")
    return ids


def _jaar(wet_id: str) -> int:
    m = re.search(r"-(\d{4})(?:-|$)", wet_id)
    return int(m.group(1)) if m else 0


def aan_te_vullen(stelsel: str) -> Iterable[str]:
    """De volgorde voor de nachtronde: de nieuwste wetten eerst (bij WA zegt het nummer niets over het jaar)."""
    return sorted(geldende_acts(stelsel), key=lambda i: (-_jaar(i), i))
