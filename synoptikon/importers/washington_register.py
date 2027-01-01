"""US-WA: de lijst van alle hoofdstukken van de Revised Code of Washington (#520), in de vorm van het `wet_id` van `us_staten` (`WA:62A.2`).

De open bestandsdienst van de wetgever (lawfilesext.leg.wa.gov/law/RCW/) heeft een map per title (`RCW  62A TITLE`) met daarin een
map per hoofdstuk (`RCW  62A.  2A CHAPTER`); dezelfde mappen die `us_staten.wa_bundel` per hoofdstuk leest. De lijst kost één verzoek
voor de inhoudsopgave en één per title (ongeveer 100); de teksten zelf (een verzoek per artikel) komen in de nachtronde, per hoofdstuk.

Wat niet meetelt: mappen die geen hoofdstuk zijn (`Images`, het bestand van de title zelf) en hoofdstukken waarvan het nummer niet in
de vorm van `us_staten` past. De Constitution staat niet in deze map. Een hoofdstuk zonder tekst (opgeheven) legt de nachtronde vast als zonder
tekst; de dekking telt het dan niet meer mee.

robots.txt: `lawfilesext.leg.wa.gov/robots.txt` bestaat niet (404, nagelezen op 01-01-2027). `app.leg.wa.gov` geeft 403 en wordt niet
opgehaald. Verzoeken gaan met de standaardpauze van een seconde per host. Een lijst die onverwacht kort is, geeft een fout: dan houdt
de dekking haar oude cijfers.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from urllib.parse import unquote

from .http import client

RCW = "https://lawfilesext.leg.wa.gov/law/RCW/"
MINSTENS = 1500  # stand van 01-01-2027: zie het issue (#520)
_TITLE = re.compile(r"RCW(\d+[A-Z]?)TITLE")
_HOOFDSTUK = re.compile(r"RCW(\d+[A-Z]?)\.(\d+[A-Z]?)CHAPTER")
_HREF = re.compile(r'href="([^"]+)"', re.I)
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `hoofdstukken`


def _mappen(html: str) -> list[tuple[str, str]]:
    """(naam zonder spaties, href) van elke verwijzing in een mapoverzicht van de server."""
    return [(re.sub(r"\s", "", unquote(h.rstrip("/").rpartition("/")[2])), h) for h in _HREF.findall(html)]


def hoofdstukken(haal: Callable[[str], str] | None = None) -> dict[str, str]:
    """wet_id → titel van alle hoofdstukken; `haal` (`pad → html`) is er voor tests."""
    uit: dict[str, str] = {}
    with client(timeout=180.0) as c:
        def net(pad: str) -> str:
            r = c.get(pad if pad.startswith("http") else "https://lawfilesext.leg.wa.gov" + pad)
            r.raise_for_status()
            return r.text

        haal = haal or net
        for _, pad in (m for m in _mappen(haal(RCW)) if _TITLE.fullmatch(m[0])):
            for naam, href in _mappen(haal(pad)):
                if m := _HOOFDSTUK.fullmatch(naam):
                    uit[f"WA:{m[1]}.{m[2]}"] = f"RCW {m[1]}.{m[2]}"
    if len(uit) < MINSTENS:
        raise RuntimeError(f"Revised Code of Washington: maar {len(uit)} hoofdstukken in de map (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    titel, _, nr = wet_id.removeprefix("WA:").partition(".")
    t, h = re.fullmatch(r"(\d+)([A-Z]?)", titel), re.fullmatch(r"(\d+)([A-Z]?)", nr)
    return (int(t[1]), t[2], int(h[1]), h[2]) if t and h else (0, titel, 0, nr)


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, per title op volgorde van hoofdstuk."""
    return sorted(hoofdstukken(), key=_sleutel)
