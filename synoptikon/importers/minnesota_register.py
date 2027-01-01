"""US-MN: de lijst van alle hoofdstukken van de Minnesota Statutes (#521), in de vorm van het `wet_id` van `us_staten` (`MN:336`).

De Table of Chapters (`revisor.mn.gov/statutes/`) verwijst per deel (`/statutes/part/<naam>`, ongeveer 100) naar een overzicht met
alle hoofdstukken van dat deel, elk met een link `/statutes/cite/<nummer>`. De lijst kost dus één verzoek voor de inhoudsopgave en
één per deel; de teksten zelf (één verzoek per hoofdstuk) komen in de nachtronde.

Een hoofdstuk zonder tekst (opgeheven) legt de nachtronde vast als zonder tekst; de dekking telt het dan niet meer mee.

robots.txt van www.revisor.mn.gov sluit alleen `/alpha/` en `/beta/` uit en noemt geen Crawl-delay (nagelezen op 01-01-2027);
`/statutes/` is dus toegestaan. Verzoeken gaan met de standaardpauze van een seconde per host. Een lijst die onverwacht kort is,
geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

import re
from collections.abc import Callable

from .http import client

TOC = "https://www.revisor.mn.gov/statutes/"
MINSTENS = 800  # stand van 01-01-2027: 1.141 hoofdstukken in 100 delen (#521)
_DEEL = re.compile(r'href="(https://www\.revisor\.mn\.gov/statutes/part/[^"]+)"', re.I)
_HOOFDSTUK = re.compile(r'href="(?:https://www\.revisor\.mn\.gov)?/statutes/cite/(\d+[A-Z]?)"', re.I)
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `hoofdstukken`


def hoofdstukken(haal: Callable[[str], str] | None = None) -> dict[str, str]:
    """wet_id → titel van alle hoofdstukken; `haal` (`url → html`) is er voor tests."""
    uit: dict[str, str] = {}
    with client(timeout=180.0) as c:
        def net(url: str) -> str:
            r = c.get(url)
            r.raise_for_status()
            return r.text

        haal = haal or net
        delen = list(dict.fromkeys(_DEEL.findall(haal(TOC))))
        for url in delen:
            for nr in _HOOFDSTUK.findall(haal(url)):
                uit[f"MN:{nr}"] = f"Minn. Stat. ch. {nr}"
    if len(uit) < MINSTENS:
        raise RuntimeError(f"Minnesota Statutes: maar {len(uit)} hoofdstukken in de delen (verwacht minstens {MINSTENS})")
    TITELS.update(uit)
    return uit


def _sleutel(wet_id: str) -> tuple:
    m = re.fullmatch(r"(\d+)([A-Z]?)", wet_id.removeprefix("MN:"))
    return (int(m[1]), m[2]) if m else (0, wet_id)


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van hoofdstuknummer."""
    return sorted(hoofdstukken(), key=_sleutel)
