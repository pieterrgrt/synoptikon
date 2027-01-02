"""US-ND: de lijst van alle hoofdstukken van de North Dakota Century Code (#564), in de vorm van het `wet_id` van `us_staten` (`ND:41-02`, `ND:4.1-01`).

De pagina `ndlegis.gov/general-information/north-dakota-century-code` noemt per title (74) alle hoofdstukken van de lopende
uitgave. Een hoofdstuk met secties staat als `<h3>Chapter 41-02 - Sales</h3>` met een tabel van de secties; een opgeheven of
gereserveerd hoofdstuk staat als kale link (`class="no-items"`, vaak `[Repealed]`) en telt niet mee. De lijst kost één verzoek
(ongeveer 9 MB); de teksten (één pdf per hoofdstuk) komen in de nachtronde.

robots.txt van ndlegis.gov sluit `/core/`, `/admin/`, `/search/` en dergelijke uit, niet `/general-information/` of `/cencode/`,
en noemt geen Crawl-delay (nagelezen op 02-01-2027). Verzoeken gaan met de standaardpauze van een seconde per host. Een lijst die
onverwacht kort is, geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable

from .http import client

URL = "https://ndlegis.gov/general-information/north-dakota-century-code"
MINSTENS = 1400  # stand van 02-01-2027: 1.740 hoofdstukken met secties in 74 titles, naast 780 opgeheven of gereserveerde (#564)
_TITLE = re.compile(r"<h2>Title ([0-9.]+) - ([^<]*)</h2>")
_HOOFDSTUK = re.compile(r"<h3>Chapter ([1-9]\d?(?:\.\d+)?-\d{2}(?:\.\d+)?) - ([^<]*)</h3>")
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `hoofdstukken`


def hoofdstukken(haal: Callable[[str], str] | None = None) -> dict[str, str]:
    """wet_id → titel van alle hoofdstukken met secties; `haal` (`url → html`) is er voor tests."""
    if haal is None:
        with client(timeout=120.0) as c:
            r = c.get(URL, follow_redirects=True)
            r.raise_for_status()
            tekst = r.text
    else:
        tekst = haal(URL)
    uit: dict[str, str] = {}
    delen = _TITLE.split(tekst)  # [voor, nr, naam, stuk, nr, naam, stuk, …]
    for nr, naam, stuk in zip(delen[1::3], delen[2::3], delen[3::3]):
        for hoofdstuk, h_naam in _HOOFDSTUK.findall(stuk):
            h_naam = re.sub(r"\s+", " ", html.unescape(h_naam)).strip()
            uit[f"ND:{hoofdstuk}"] = f"North Dakota Century Code title {nr}, chapter {hoofdstuk}: {h_naam}"
    if len(uit) < MINSTENS:
        raise RuntimeError(f"North Dakota Century Code: maar {len(uit)} hoofdstukken in de lijst (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    m = re.fullmatch(r"(\d+)(?:\.(\d+))?-(\d+)(?:\.(\d+))?", wet_id.removeprefix("ND:"))
    return (0, *(int(x or 0) for x in m.groups())) if m else (1, 0, 0, 0, 0)


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van nummer."""
    return sorted(hoofdstukken(), key=_sleutel)
