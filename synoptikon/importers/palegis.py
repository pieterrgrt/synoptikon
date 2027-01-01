"""US-PA: Pennsylvania Consolidated Statutes (palegis.us), de officiële tekst van de Pennsylvania General Assembly.

Id = titelnummer, bijvoorbeeld `13` (Commercial Code, met de UCC) of `15` (Corporations and Unincorporated
Associations). Eén verzoek per titel: `/statutes/consolidated/view-statute?84&iFrame=true&txtType=HTM&ttl=<titel>` is de
HTML die de pagina zelf in een iframe laadt (3–7 MB per titel). De tekst is verdeeld met `<div class="Comment">`-markeringen:
`<titel>c<nummer>h` kop van een hoofdstuk (regels “CHAPTER 13”, de naam, dan “Sec.” en de inhoudsopgave), `…s` een
section (eerste alinea vet: “§ 1301. Opschrift.”, daarna de leden), `…v` de wijzigingsgeschiedenis (“(July 1, 2024,
P.L.450 …)”, aantekeningen over amendementen): die valt weg, net als alles na `<titel>cax` (appendix). `versie` is de
datum van ophalen: de site noemt geen consolidatiedatum.

robots.txt (22-12-2026): Crawl-delay 5, /cfdocs/ en /legislation/bills/* uitgesloten; /statutes/ staat toe.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.palegis.us"
_MARKERING = re.compile(r'<div class="Comment">\s*([^<]*?)\s*</div>')
_ALINEA = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S)
_KOP = re.compile(r"§\s*([\dA-Z]+(?:\.\d+[A-Z]?)*)\.\s*(.*)$", re.S)  # ook `§ 2709.1. Stalking.`
_HOOFDSTUK = re.compile(r"^(?:ARTICLE|CHAPTER|SUBCHAPTER|PART|SUBPART|DIVISION)\b", re.I)


def _tekst(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s).replace("\xa0", " ").replace("\u200b", "")).strip()


def _alineas(blok: str) -> list[str]:
    return [t for t in (_tekst(m.group(1)) for m in _ALINEA.finditer(blok)) if t]


def _pad(blok: str) -> str | None:
    regels = []
    for t in _alineas(blok):
        if t.lower().startswith("sec"):
            break
        regels.append(t)
    return " · ".join(regels[:2]) if regels and _HOOFDSTUK.match(regels[0]) else None


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    """Eén titel van de Consolidated Statutes."""
    tekst = data.decode("utf-8", "replace")
    artikelen: list[Artikel] = []
    pad: str | None = None
    marks = list(_MARKERING.finditer(tekst))
    for i, m in enumerate(marks):
        if m.group(1).endswith("ax"):
            break  # appendix
        soort = m.group(1)[-1:]
        blok = tekst[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(tekst)]
        if soort == "h":
            pad = _pad(blok) or pad
        elif soort == "s":
            alineas = _alineas(blok)
            k = _KOP.match(alineas[0]) if alineas else None
            if not k:
                continue
            artikelen.append(Artikel(nummer=k.group(1), tekst="\n\n".join(alineas[1:]) or "(repealed)",
                                     opschrift=k.group(2).rstrip(".").strip() or None, pad=pad))
    return Geparseerd(wet_id=wet_id, titel=titel or f"Pennsylvania Consolidated Statutes Title {wet_id}",
                      versie=date.today().isoformat(),
                      bron_url=bron_url or f"{BASIS}/statutes/consolidated/view-statute?txtType=HTM&ttl={wet_id}",
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    if not re.fullmatch(r"\d{1,2}", wet_id):
        raise ValueError(f"ongeldig Pennsylvania-id {wet_id!r} (verwacht een titelnummer, bijv. 13)")
    with client(timeout=300.0) as c:
        r = c.get(f"{BASIS}/statutes/consolidated/view-statute?84&iFrame=true&txtType=HTM&ttl={int(wet_id):02d}")
        r.raise_for_status()
    g = parse(r.content, wet_id, titel=titel)
    if not g.artikelen:
        raise RuntimeError(f"Pennsylvania Consolidated Statutes titel {wet_id}: geen sections gevonden")
    return g
