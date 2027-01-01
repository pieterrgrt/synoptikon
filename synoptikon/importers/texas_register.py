"""US-TX: de lijst van alle hoofdstukken van de Texas Statutes (#519), in de vorm van het `wet_id` van `us_staten` (`TX:BC.2`).

De site (statutes.capitol.texas.gov) is een Angular-app; de lijst van wetboeken staat in `assets/StatuteCodeDownloads.json`
en de officiële downloads per wetboek als `https://tcss.legis.texas.gov/resources/Zips/<code>.htm.zip` (HTML, één bestand per
hoofdstuk, dezelfde bestanden als `us_staten` per hoofdstuk ophaalt). Van elke zip leest `zipfile` met Range-verzoeken alleen de
centrale directory (`california_register._OpAfstand`): de namen zijn de noemer, de teksten komen in de nachtronde.

Wat niet meetelt: de Texas Constitution (`CN`), de niet-gecodificeerde Insurance Code (`I1`, artikelen in een andere opbouw dan
`Sec. 1.001`; de parser geeft er geen sections voor) en de oude Civil Statutes (`CV`): `us_staten` leest ze niet. Verder bestanden met een oude of afwijkende
naam in de zip (`BC.121.V2`, `ED.51-OLD`, `CV.1.0`): alleen `<wetboek>.<nummer>[letter]` is een hoofdstuk. Een hoofdstuk zonder
sections (opgeheven) legt de nachtronde vast als zonder tekst; de dekking telt het dan niet meer mee.

robots.txt: `tcss.legis.texas.gov/robots.txt` bestaat niet (404) en `statutes.capitol.texas.gov/robots.txt` geeft de startpagina
terug (beide nagelezen op 01-01-2027); er zijn geen voorwaarden gevonden die dit ophalen verbieden. Verzoeken gaan met de standaardpauze
van een seconde per host. Een lijst die onverwacht kort is, geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Callable

from .california_register import _OpAfstand
from .http import client

CODES = "https://statutes.capitol.texas.gov/assets/StatuteCodeDownloads.json"
ZIP = "https://tcss.legis.texas.gov/resources/Zips/{code}.htm.zip"
# Stand van 01-01-2027: 4.914 hoofdstukken in 28 wetboeken.
MINSTENS = 4000
UITGESLOTEN = ("CN", "I1", "CV")
_HOOFDSTUK = re.compile(r"[A-Z]{2}\.(\d+)([A-Z]?)")
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `hoofdstukken`


def _json(c) -> list[dict]:
    r = c.get(CODES)
    r.raise_for_status()
    return r.json()["StatuteCode"]


def _namen_in_zip(c, code: str) -> list[str]:
    z = zipfile.ZipFile(io.BufferedReader(_OpAfstand(c, ZIP.format(code=code)), buffer_size=1 << 18))
    with z:
        return z.namelist()


def hoofdstukken(codes: list[dict] | None = None, namen: Callable[[str], list[str]] | None = None) -> dict[str, str]:
    """wet_id → titel van alle hoofdstukken van alle wetboeken; `codes` en `namen` (`code → bestandsnamen`) zijn er voor tests."""
    uit: dict[str, str] = {}
    with client(timeout=180.0) as c:
        for w in codes if codes is not None else _json(c):
            code = w["code"]
            if code in UITGESLOTEN:
                continue
            for naam in (namen or (lambda k: _namen_in_zip(c, k)))(code):
                deel = naam.upper().removesuffix(".HTM")
                m = _HOOFDSTUK.fullmatch(deel)
                if naam.lower().endswith(".htm") and m and deel.startswith(code + "."):
                    uit[f"TX:{deel}"] = f"Texas {w['CodeName']}, chapter {deel.partition('.')[2]}"
    if len(uit) < MINSTENS:
        raise RuntimeError(f"Texas Statutes: maar {len(uit)} hoofdstukken in de downloads (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    code, _, nr = wet_id.removeprefix("TX:").partition(".")
    m = _HOOFDSTUK.fullmatch(f"{code}.{nr}")
    return (code, int(m[1]), m[2]) if m else (code, 0, nr)


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, per wetboek op volgorde van hoofdstuk."""
    return sorted(hoofdstukken(), key=_sleutel)
