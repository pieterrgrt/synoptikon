"""US-CT: de lijst van alle hoofdstukken van de General Statutes of Connecticut (#539), in de vorm van het `wet_id` van `us_staten` (`CT:chap_742`).

De titellijst (`cga.ct.gov/current/pub/titles.htm`) verwijst naar een pagina per title (`title_42a.htm`), met per hoofdstuk een rij:
`Chapter 742` met de naam en een link naar de tekst (`chap_742.htm`). Title 42a (UCC) en een paar andere titles hebben articles in
plaats van chapters (`art_002.htm`). De lijst kost dus één verzoek voor de titellijst en één per title (ruim tachtig); de teksten zelf
(één verzoek per hoofdstuk, plus het supplement) komen in de nachtronde.

Een hoofdstuk dat volgens zijn rij geheel is opgeheven, vervallen of gereserveerd (`Repealed`, `Obsolete`, `Reserved`) telt niet mee.
Een hoofdstuk zonder sections legt de nachtronde vast als zonder tekst; de dekking telt het dan niet meer mee.

robots.txt van www.cga.ct.gov sluit `/current/` niet uit en noemt geen Crawl-delay (nagelezen op 02-01-2027). Verzoeken gaan met de
standaardpauze van een seconde per host. Een lijst die onverwacht kort is, geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable

from .http import client

BASIS = "https://www.cga.ct.gov/current/pub"
TITELLIJST = f"{BASIS}/titles.htm"
MINSTENS = 900  # stand van 02-01-2027: 1.020 hoofdstukken en articles in 81 titles (#539)
_TITLE = re.compile(r'href="(title_\d+[a-z]*\.htm)"', re.I)
_RIJ = re.compile(
    r'<td class="left_40pct"><a class="toc_ch_link" href="((?:chap|art)_\d{3}[a-z]*)\.htm">[^<]*</a>[^\n]*</td>\s*'
    r'<td><a class="toc_ch_link" href="[^"]*">([^<]*)</a>([^\n]*)</td>')
_WEG = re.compile(r"repealed|obsolete|reserved", re.I)
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `hoofdstukken`


def _eenheid(sleutel: str) -> str:
    soort, _, nr = sleutel.partition("_")
    return f"{'Article' if soort == 'art' else 'Chapter'} {int(nr[:3])}{nr[3:]}"


def hoofdstukken(haal: Callable[[str], str] | None = None) -> dict[str, str]:
    """wet_id → titel van alle hoofdstukken en articles; `haal` (`url → html`) is er voor tests."""
    uit: dict[str, str] = {}
    with client(timeout=60.0) as c:
        def net(url: str) -> str:
            r = c.get(url, follow_redirects=True)
            r.raise_for_status()
            return r.text

        haal = haal or net
        for pagina in dict.fromkeys(_TITLE.findall(haal(TITELLIJST))):
            titel = pagina.removeprefix("title_").removesuffix(".htm")
            for sleutel, naam, rest in _RIJ.findall(haal(f"{BASIS}/{pagina}")):
                if _WEG.search(rest):
                    continue
                naam = re.sub(r"\s+", " ", html.unescape(naam)).strip()
                uit[f"CT:{sleutel}"] = f"Conn. Gen. Stat. title {titel}, {_eenheid(sleutel).lower()}: {naam}"
    if len(uit) < MINSTENS:
        raise RuntimeError(f"General Statutes of Connecticut: maar {len(uit)} hoofdstukken in de titlepagina's (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    m = re.fullmatch(r"(chap|art)_(\d{3})([a-z]*)", wet_id.removeprefix("CT:"))
    return (0, int(m[2]), m[3], m[1]) if m else (1, 0, wet_id, "")


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van nummer."""
    return sorted(hoofdstukken(), key=_sleutel)
