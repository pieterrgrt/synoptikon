"""GA: Journal officiel van Gabon (journal-officiel.ga), de grondwet van 19 december 2024 als HTML.

`/21489-002-r-2024/` is de loi référendaire n°002-R/2024: `TITRE …`, `CHAPITRE …` en dan `Article Premier :` of
`Article 12 :` met de tekst op de regels erna; `Fait à Libreville` sluit af. De rubriek met wetboeken toont alleen
omslagen zonder tekst en de pagina "Constitution" geeft nog de vervangen grondwet van 1991. robots.txt bestaat niet
(het pad geeft een HTML-pagina, 23-12-2026).
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd
from .http import client

PAGINAS = {"constitution": "https://journal-officiel.ga/21489-002-r-2024/"}
VERSIE = "2024-12-19"
_BLOK = re.compile(r"(?i)</div>|</p>|<br\s*/?>|</h\d>|</tr>|</li>")
_ARTIKEL = re.compile(r"^Article\s+(Premier|1er|\d+)\s*(?::|\.-|$)\s*(.*)$", re.I)
_KOP = re.compile(r"^(TITRE|CHAPITRE|SECTION)\s+[\wÉ]+")
_NIVEAU = ("TITRE", "CHAPITRE", "SECTION")


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    regels = (" ".join(html.unescape(re.sub(r"<[^>]+>", "", x.replace("\n", " "))).replace("\xa0", " ").split())
              for x in _BLOK.split(data.decode("utf-8", "replace")))
    artikelen: list[Artikel] = []
    niveaus: dict[str, str] = {}
    nummer = pad = None
    alineas: list[str] = []

    def sluit() -> None:
        nonlocal nummer, alineas
        if nummer is not None and alineas:
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas), pad=pad))
        nummer, alineas = None, []

    for regel in filter(None, regels):
        if regel.startswith("Fait à Libreville") and artikelen:
            break
        if m := _ARTIKEL.match(regel):
            sluit()
            nummer = "1" if m.group(1).lower() in ("premier", "1er") else m.group(1)
            pad = " › ".join(niveaus[n] for n in _NIVEAU if n in niveaus) or None
            if m.group(2):
                alineas.append(m.group(2))
        elif m := _KOP.match(regel):
            sluit()
            for lager in _NIVEAU[_NIVEAU.index(m.group(1)):]:
                niveaus.pop(lager, None)
            niveaus[m.group(1)] = regel
        elif nummer is not None:
            alineas.append(regel)
    sluit()
    if not artikelen:
        raise ValueError(f"journal-officiel.ga: geen artikelen in {wet_id}")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=VERSIE, bron_url=PAGINAS.get(wet_id),
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(PAGINAS[wet_id])
        r.raise_for_status()
    return parse(r.content, wet_id, titel)
