"""US-IA: de lijst van alle hoofdstukken van de Iowa Code (#563), in de vorm van het `wet_id` van `us_staten` (`IA:554`, `IA:4A`).

De pagina `legis.iowa.gov/law/iowaCode/chapters?title=<I…XVI>` noemt per title (zestien) alle hoofdstukken van de lopende
uitgave, met een rij per hoofdstuk (`Chapter 4A - STATE BOARDS`) en een link naar de rtf. Hoofdstuknummers die de bron
als `RESERVED` markeert (rijklasse `reservedChapterRow`, verborgen in de pagina zelf), tellen niet mee; hetzelfde geldt voor
een naam die met `Repealed`, `Transferred` of `Reserved` eindigt. De lijst kost zestien verzoeken; de teksten (één rtf per
hoofdstuk) komen in de nachtronde.

robots.txt van www.legis.iowa.gov sluit alleen `/chambers/` uit en noemt geen Crawl-delay (nagelezen op 02-01-2027). Verzoeken gaan
met de standaardpauze van een seconde per host. Een lijst die onverwacht kort is, geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable

from .http import client

BASIS = "https://www.legis.iowa.gov/law/iowaCode/chapters?title="
TITLES = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI")
MINSTENS = 1200  # stand van 02-01-2027: 1.448 hoofdstukken in 16 titles, naast 442 gereserveerde (#563)
_RIJ = re.compile(r"<tr\s*([^>]*)>\s*<td>Chapter (\d{1,3}[A-Z]?) - ([^<]*)</td>")
_WEG = re.compile(r"\b(?:repealed|transferred|reserved)\b\W*$", re.I)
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
        for title in TITLES:
            for klasse, nr, naam in _RIJ.findall(haal(BASIS + title)):
                naam = re.sub(r"\s+", " ", html.unescape(naam)).strip()
                if "reservedChapterRow" in klasse or _WEG.search(naam):
                    continue
                uit[f"IA:{nr}"] = f"Iowa Code title {title}, chapter {nr}: {naam.title() if naam.isupper() else naam}"
    if len(uit) < MINSTENS:
        raise RuntimeError(f"Iowa Code: maar {len(uit)} hoofdstukken in de titlelijsten (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    m = re.fullmatch(r"(\d+)([A-Z]*)", wet_id.removeprefix("IA:"))
    return (0, int(m[1]), m[2]) if m else (1, 0, wet_id)


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van nummer."""
    return sorted(hoofdstukken(), key=_sleutel)
