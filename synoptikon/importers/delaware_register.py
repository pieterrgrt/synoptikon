"""US-DE: de lijst van alle hoofdstukken van de Delaware Code (#553), in de vorm van het `wet_id` van `delcode` (`8/1`, `6/2A`).

De voorpagina (`delcode.delaware.gov/`) noemt de 31 titels (`title<N>/index.html`, zonder de grondwet); een titlepagina
verwijst per hoofdstuk (en per artikel van de UCC, dat hier als hoofdstuk meetelt) naar de statische HTML
(`title6/c002A/index.html`). De lijst kost dus één verzoek voor de voorpagina en één per titel (31); de teksten zelf
(één verzoek per hoofdstuk, plus per subhoofdstuk) komen in de nachtronde.

Een hoofdstuk dat volgens zijn regel is opgeheven, gereserveerd, verlopen of weggelaten (`[Repealed]`, `[Reserved]`,
`[Expired]`, `[Omitted]`) telt niet mee. Van een hoofdstuk met twee versies (een oude `[Effective until …]` en de
geldende) blijft alleen de geldende staan. Titel 6 heeft daarnaast artikel 12 van de UCC en hoofdstuk 12 (de False
Claims Act) naast elkaar, met hetzelfde nummer maar een eigen adres (`c012` en `c012_1`): die houden hun eigen `wet_id`
(`6/12` en `6/12_1`). Een hoofdstuk zonder sections legt de nachtronde vast als zonder tekst; de dekking telt het dan
niet meer mee.

robots.txt van delcode.delaware.gov bestaat niet (404, 02-01-2027); de site noemt geen expliciete hergebruiklicentie
(nagelezen 02-01-2027). Verzoeken gaan met de standaardpauze van een seconde per host. Een lijst die onverwacht kort is,
geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable

from .http import client

BASIS = "https://delcode.delaware.gov"
TOC = f"{BASIS}/"
MINSTENS = 1100  # stand van 02-01-2027: 1.249 hoofdstukken in 31 titles (#553)
_TITLE = re.compile(r"title(\d+)/index\.html")
_RIJ = re.compile(r'<div class="title-links">\s*<a href="([^"]*)">\s*(.*?)\s*</a>\s*</div>', re.S)
_PAD = re.compile(r"\.\./title(\d+)/c(\d+)([a-z]*)(_\d+)?/index\.html$")
_WEG = re.compile(r"\[\s*(?:REPEALED|RESERVED|EXPIRED|OMITTED)\b[^\]]*\]", re.I)
_OUD = re.compile(r"\[\s*effective until\b", re.I)
_PREFIX = re.compile(r"(?:Chapter|Article)\s+\S+\.\s*", re.I)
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
        for titel in dict.fromkeys(_TITLE.findall(haal(TOC))):
            for href, label in _RIJ.findall(haal(f"{BASIS}/title{int(titel)}/index.html")):
                naam = re.sub(r"\s+", " ", html.unescape(label)).strip()
                m = _PAD.fullmatch(href.strip())
                if not m or int(m[1]) != int(titel) or _WEG.search(naam) or _OUD.search(naam):
                    continue
                t, nr, letter, suffix = int(m[1]), int(m[2]), m[3].upper(), m[4] or ""
                naam = _PREFIX.sub("", naam)
                uit[f"{t}/{nr}{letter}{suffix}"] = f"Del. Code title {t}, ch. {nr}{letter}: {naam}"
    if len(uit) < MINSTENS:
        raise RuntimeError(f"Delaware Code: maar {len(uit)} hoofdstukken in de titlelijsten (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    m = re.fullmatch(r"(\d+)/(\d+)([A-Z]*)(_\d+)?", wet_id)
    return (int(m[1]), int(m[2]), m[3], int((m[4] or "_0")[1:])) if m else (0, 0, wet_id, 0)


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, per titel op volgorde van hoofdstuk."""
    return sorted(hoofdstukken(), key=_sleutel)
