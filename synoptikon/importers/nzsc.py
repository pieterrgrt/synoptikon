"""Supreme Court of New Zealand, van de site van de gerechten (courtsofnz.govt.nz; #327).

Alleen de pagina met uitspraken van openbaar belang van de laatste 90 dagen. De volledige lijst
(`/the-courts/supreme-court/judgments-supreme`) zit achter een controle op menselijke bezoekers (AWS WAF, 23-12-2026);
geen omweg, dus oudere uitspraken ontbreken en wat hier staat groeit vanaf de eerste import.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable, Iterator

from sqlalchemy.orm import Session

from . import uitspraak_opslag as opslag

BASIS = "https://www.courtsofnz.govt.nz"
LIJST = f"{BASIS}/judgments/supreme-court"
_BEGIN = re.compile(r"^(?:\[\d{1,3}\]\s*\S|JUDGMENT OF THE COURT|REASONS\b|Solicitors?\s*:)")
_RUIS = re.compile(r"\[\d{4}\] NZSC \d+ \[\d{1,2} \w+ \d{4}\]$")  # voetregel met zaaknaam, nummer en datum


def _veld(blok: str, naam: str) -> str | None:
    m = re.search(rf'judgment__text">\s*{naam}\s*</span>.*?judgment__content">.*?judgment__text">(.*?)</span>', blok, re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m.group(1))).split()) if m else None


def lees(pagina: str) -> list[opslag.Gelezen]:
    uit = []
    for blok in re.split(r'<div class="judgment">', pagina)[1:]:
        nummer = re.search(r"\[\d{4}\] NZSC \d+", _veld(blok, "Case number") or "")
        pdf = re.search(r'href="(/assets/[^"]*NZSC[^"]*\.pdf)"', blok)
        if not nummer or not pdf:
            continue
        url = BASIS + html.unescape(pdf.group(1))
        uit.append(opslag.Gelezen(bron_id=nummer.group(0), titel=_veld(blok, "Case name") or "",
                                  datum=opslag.datum(_veld(blok, "Date of Judgment")), pdf_url=url, bron_url=url))
    return uit


def lijst(c) -> Iterator[opslag.Gelezen]:
    r = c.get(LIJST)
    r.raise_for_status()
    yield from lees(r.text)


def tekst(regels: list[str]) -> str | None:
    return opslag.alineas(regels, _BEGIN, _RUIS)


def importeer(db: Session, limiet: int | None = None, opnieuw: bool = False,
              melding: Callable[[str], None] = print, c=None, **nacht) -> opslag.Resultaat:
    return opslag.importeer(db, "NZ", "NZ-SC", lijst, tekst, limiet, opnieuw, melding, c, noten=True, **nacht)
