"""BS, TO, MH: de lijst van alle geldende principal Acts (#569), in de vorm van het `wet_id` van `legbs`, `pacleg` en `rmiparliament`.

De drie sites draaien op hetzelfde Joomla-register (Pacific-achtige `cms/legislation`):

* BS (`laws.bahamas.gov.bs`, By Alphabetical Order) en TO (`ago.gov.to`, Current Revised Edition, By Title): een openbaar formulier,
  één POST per beginletter (`submit4=<letter>`); 26 verzoeken per stelsel. Het id is `<letter>-<jaar>-<nr>` (BS) of `TO-<letter>-<jaar>-<nr>`
  (TO), met het wetnummer uit het pdf-pad `LEGISLATION/PRINCIPAL/<jaar>/<jaar>-<nr>/`. BS geeft per wet een rij met de pdf; TO geeft per wet
  geschiedenistabel met alle versies, ook die in het Tongaans (bestandsnaam eindigt op `_<versie>x.pdf`), en die valt af.
* MH (`rmiparliament.org`, Acts of the Nitijela By Title): één pagina; het id is `<jaar>-<nr>`.

De lijst telt alleen `PRINCIPAL` (geen ingetrokken of nog niet geldende wetten, geen subordinate of amending). Hij onthoudt ook de huidige pdf van
elke wet (`PDF`), zodat de nachtronde per wet één verzoek doet in plaats van twee.

robots.txt van alle drie de sites sluit alleen systeemmappen uit (`/cms/administrator/` enzovoort) en noemt geen Crawl-delay (nagelezen op
02-01-2027). Verzoeken gaan met de standaardpauze van een seconde per host. Een lijst die onverwacht kort is, geeft een fout: dan houdt de
dekking haar oude cijfers.
"""
from __future__ import annotations

import html
import re
import string
from collections.abc import Callable

from .http import client

# stand van 02-01-2027 (#569): BS 681, TO 247, MH 296 unieke principal-paden; de grens ligt ruim eronder
MINSTENS = {"BS": 600, "TO": 220, "MH": 260}
BRON = {"BS": "Bahamas Laws Online (laws.bahamas.gov.bs)", "TO": "Attorney General's Office van Tonga (ago.gov.to)",
        "MH": "Acts of the Nitijela (rmiparliament.org)"}
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `lijst`
PDF: dict[str, str] = {}  # wet_id → url van de huidige pdf, gevuld door `lijst`

_RIJ = re.compile(r'<a class="npWrap" href="(/cms/images/LEGISLATION/PRINCIPAL/\d{4}/(\d{4}-[0-9A-Z]{4,5})/[^"]*?(?:_(\d+))?\.pdf)"[^>]*>(.*?)</a>', re.S)
# TO: de rijen van de tabel (`<a href=`); de geschiedenistabellen in de modals beginnen met `<a style=` en tellen niet mee
_TO_RIJ = re.compile(r'<a href="(/cms/images/LEGISLATION/PRINCIPAL/\d{4}/(\d{4}-[0-9A-Z]{4,5})/([^"/]*?)(?:_(\d+))?\.pdf)"[^>]*>(.*?)</a>', re.S)
_WEG = re.compile(r"<[^>]+>")


def _schoon(tekst: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_WEG.sub("", tekst)).replace("\xa0", " ")).strip()


def _rijen(pagina: str) -> dict[str, tuple[str, str]]:
    """nummer (`1904-0037`, soms met een letter: `2025-0036A`) → (titel, url van de hoogste versie) uit de rijen van BS en MH."""
    uit: dict[str, tuple[str, int, str]] = {}
    for url, nr, versie, binnen in _RIJ.findall(pagina):
        titel = re.sub(r"\s*\[\d+\]$", "", _schoon(binnen))
        if nr not in uit or int(versie or 0) > uit[nr][1]:
            uit[nr] = (titel, int(versie or 0), html.unescape(url))
    return {nr: (t, u) for nr, (t, _, u) in uit.items()}


def _tabel(pagina: str) -> dict[str, tuple[str, str]]:
    """nummer → (titel, url van de hoogste Engelse versie) uit de rijen van TO (de Tongaanse bestanden eindigen op `_<versie>x.pdf`)."""
    uit: dict[str, tuple[str, int, str]] = {}
    for url, nr, naam, versie, binnen in _TO_RIJ.findall(pagina):
        if re.search(r"_\d+x$", naam):
            continue
        titel = re.sub(r"\s*\[\d+\]$", "", _schoon(binnen))
        if nr not in uit or int(versie or 0) > uit[nr][1]:
            uit[nr] = (titel, int(versie or 0), html.unescape(url))
    return {nr: (t, u) for nr, (t, _, u) in uit.items()}


def _net(stelsel: str, letter: str | None) -> str:
    from . import legbs, pacleg, rmiparliament

    url = {"BS": legbs.LIJST, "TO": pacleg.LIJST, "MH": rmiparliament.LIJST}[stelsel]
    with client(timeout=120.0) as c:
        r = c.post(url, data={"submit4": letter}) if letter else c.get(url)
        r.raise_for_status()
        return r.text


def lijst(stelsel: str, haal: Callable[[str, str | None], str] | None = None) -> dict[str, str]:
    """wet_id → titel van alle geldende principal Acts; `haal` (`stelsel, letter → html`) is er voor tests."""
    haal = haal or _net
    basis = "https://" + {"BS": "laws.bahamas.gov.bs", "TO": "ago.gov.to", "MH": "rmiparliament.org"}[stelsel]
    uit: dict[str, str] = {}
    pdf: dict[str, str] = {}
    for letter in ([None] if stelsel == "MH" else string.ascii_uppercase):
        pagina = haal(stelsel, letter)
        for nr, (titel, url) in (_tabel(pagina) if stelsel == "TO" else _rijen(pagina)).items():
            wet_id = {"BS": f"{letter}-{nr}", "TO": f"TO-{letter}-{nr}", "MH": nr}[stelsel]
            uit[wet_id] = titel
            pdf[wet_id] = basis + url
    if len(uit) < MINSTENS[stelsel]:
        raise RuntimeError(f"{BRON[stelsel]}: maar {len(uit)} wetten in de lijst (verwacht minstens {MINSTENS[stelsel]})")
    TITELS.update(uit)
    PDF.update(pdf)
    return uit


def aan_te_vullen(stelsel: str, haal: Callable[[str, str | None], str] | None = None) -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van jaar en nummer."""
    return sorted(lijst(stelsel, haal), key=lambda i: i.rpartition("-")[0][-4:] + i[-5:])
