"""US-SC: de lijst van alle hoofdstukken van de South Carolina Code of Laws (#536), in de vorm van het `wet_id` van `us_staten` (`SC:36.2A`).

De inhoudsopgave (`scstatehouse.gov/code/statmast`) verwijst naar een pagina per title (`/code/title36`), met per hoofdstuk een
rij: `CHAPTER 2A - COMMERCIAL CODE—LEASES` en een link naar de tekst (`/code/t36c002A.php`). De lijst kost dus één verzoek voor de
inhoudsopgave en één per title (63); de teksten zelf (één verzoek per hoofdstuk) komen in de nachtronde.

Title 62 (Probate Code) heeft articles in plaats van chapters, met hetzelfde soort adres. Een hoofdstuk dat volgens zijn kop in zijn
geheel is opgeheven of leeg (`[REPEALED]`, `RESERVED`) telt niet mee. De staatsgrondwet staat niet in deze lijst.
Een hoofdstuk zonder sections legt de nachtronde vast als zonder tekst; de dekking telt het dan niet meer mee.

robots.txt van www.scstatehouse.gov sluit `/code/` niet uit en noemt geen Crawl-delay (nagelezen op 01-01-2027). Verzoeken gaan met de
standaardpauze van een seconde per host. Een lijst die onverwacht kort is, geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable

from .http import client

BASIS = "https://www.scstatehouse.gov"
TOC = f"{BASIS}/code/statmast"  # zonder `.php`: dat adres verwijst door en kost dan twee verzoeken
MINSTENS = 1000  # stand van 01-01-2027: 1.300 hoofdstukken in 63 titles (#536)
_TITLE = re.compile(r'href="(/code/title\d+)\.php"', re.I)
_RIJ = re.compile(r'<td>\s*(?:CHAPTER|ARTICLE)\s+\w+\s*-\s*([^<]*)</td>\s*<td>\s*<a href="/code/t(\d+)c(\d+)([A-Z]?)\.php"', re.I)
_WEG = re.compile(r"\[\s*(?:REPEALED|RESERVED|EXPIRED)[^\]]*\]$|^(?:REPEALED|RESERVED)$", re.I)
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `hoofdstukken`


def hoofdstukken(haal: Callable[[str], str] | None = None) -> dict[str, str]:
    """wet_id → titel van alle hoofdstukken; `haal` (`url → html`) is er voor tests."""
    uit: dict[str, str] = {}
    with client(timeout=60.0) as c:
        def net(url: str) -> str:
            r = c.get(url, follow_redirects=True)
            r.raise_for_status()
            return r.text

        haal = haal or net
        for pad in dict.fromkeys(_TITLE.findall(haal(TOC))):
            for naam, titel, nr, letter in _RIJ.findall(haal(BASIS + pad)):
                naam = re.sub(r"\s+", " ", html.unescape(naam)).strip()
                if not _WEG.search(naam):
                    uit[f"SC:{int(titel)}.{int(nr)}{letter.upper()}"] = f"S.C. Code title {int(titel)}, ch. {int(nr)}{letter.upper()}: {naam}"
    if len(uit) < MINSTENS:
        raise RuntimeError(f"South Carolina Code of Laws: maar {len(uit)} hoofdstukken in de titlelijsten (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    m = re.fullmatch(r"(\d+)\.(\d+)([A-Z]?)", wet_id.removeprefix("SC:"))
    return (int(m[1]), int(m[2]), m[3]) if m else (0, 0, wet_id)


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, per title op volgorde van hoofdstuk."""
    return sorted(hoofdstukken(), key=_sleutel)
