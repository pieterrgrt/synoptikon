"""MV: de grondwet van de Maldiven (2008), Engelse vertaling op de site van het President's Office (#317).

Geen robots.txt op presidency.gov.mv (404) en het bestand is vrij op te halen (23-12-2026). De pdf heeft de
opschriften als kantlijn links van de tekst; daarom wordt de opmaak van pypdf ("layout") gebruikt.
"""
from __future__ import annotations

import io
import re

from pypdf import PdfReader

from . import Artikel, Geparseerd
from .http import client

URL = "https://storage.googleapis.com/presidency.gov.mv/Documents/ConstitutionOfMaldives.pdf"
_KANT = re.compile(r"^([^\s(\d][^\d]{0,30}?)(?:\s{2,}|\s*(?=\d{1,3}\.\s)|\s*$)(.*)$")
_KOP = re.compile(r"^(\d{1,3})\.\s*(.*)$")
_HOOFDSTUK = re.compile(r"^CHAPTER\s+[IVXL]+$")
_TUSSENKOP = re.compile(r"^\s{5,}[A-Z][A-Z’ -]{5,}$")  # "ELECTIONS COMMISSION", in het midden van de regel
# een stuk dat rechts boven een artikelkop zweeft: "Function of            s should be guided in" / "members  75.  Members of the People’s Majli"
_ZWEVEND = re.compile(r"^(\S.{0,30}?)\s{8,}(\S.*)$")
_SLOT = re.compile(r"^(?:FIRST\s+)?SCHEDULE\b")
_ONDERDEEL = re.compile(r"^(?:\([a-z]{1,4}\)|\d{1,2}\.)")


def regels(data: bytes) -> list[str]:
    return [r for p in PdfReader(io.BytesIO(data)).pages for r in p.extract_text(extraction_mode="layout").split("\n")]


def _rechtgezet(regels: list[str]) -> list[str]:
    """Het einde van een kopregel staat soms een halve regel te hoog; het sluit precies aan op waar die kopregel ophoudt."""
    uit = list(regels)
    for i, (regel, volgende) in enumerate(zip(regels, regels[1:])):
        m = _ZWEVEND.match(regel)
        if m and re.match(r"^.{0,40}?\s\d{1,3}\.\s", volgende) and 0 <= m.start(2) - len(volgende.rstrip()) <= 6:
            uit[i], uit[i + 1] = m.group(1), volgende.rstrip() + m.group(2)
    return uit


def artikelen(regels: list[str]) -> list[Artikel]:
    """De tekst begint na de inhoudsopgave, bij het laatste "CHAPTER I"."""
    regels = _rechtgezet(regels)
    start = max((i for i, r in enumerate(regels) if r.strip() == "CHAPTER I"), default=0)
    uit: list[tuple[Artikel, list[str], list[str]]] = []  # artikel, kantlijn, alinea's
    hoofdstuk: str | None = None
    onderdeel: str | None = None
    titel_volgt = False
    kant_open = False
    wacht: list[str] = []  # kantlijn die vóór het nummer begint
    for regel in regels[start:]:
        kaal = " ".join(regel.split())
        if not kaal or kaal.isdigit():
            kant_open = kant_open and bool(kaal)  # een witregel sluit het opschrift in de kantlijn
            titel_volgt = titel_volgt and _HOOFDSTUK.match(hoofdstuk) is not None  # en de titel van het hoofdstuk
            continue
        if _SLOT.match(kaal) and uit:
            break
        if _HOOFDSTUK.match(kaal):
            hoofdstuk, onderdeel, titel_volgt, kant_open = kaal, None, True, False
            continue
        if titel_volgt and kaal == kaal.upper() and regel[0].isspace():
            hoofdstuk += " " + kaal
            continue
        titel_volgt = False
        if _TUSSENKOP.match(regel):
            onderdeel, kant_open = kaal, False
            continue
        kant = _KANT.match(regel)
        links, rest = (kant.group(1).strip(), kant.group(2).strip()) if kant else (None, kaal)
        kop = _KOP.match(" ".join(rest.split()))
        if kop and int(kop.group(1)) == len(uit) + 1:
            uit.append((Artikel(nummer=kop.group(1), tekst="", pad=" › ".join(k for k in (hoofdstuk, onderdeel) if k) or None),
                        [*wacht, *([links] if links else [])], [kop.group(2)] if kop.group(2) else []))
            wacht, kant_open = [], True
            continue
        if links:
            if kant_open:
                uit[-1][1].append(links)
            else:
                wacht.append(links)
        rest = " ".join(rest.split())
        if not rest or not uit:
            continue
        if not links:
            kant_open = False
        alineas = uit[-1][2]
        if wacht:  # tussen kantlijn en nummer staat geen tekst van het vorige artikel
            alineas, wacht = uit[-1][2], []
        if not alineas or (_ONDERDEEL.match(rest) and not alineas[-1].endswith(("article", "articles"))):
            alineas.append(rest)
        else:
            alineas[-1] += " " + rest
    for artikel, kantlijn, alineas in uit:
        artikel.opschrift = " ".join(kantlijn) or None
        artikel.tekst = "\n\n".join(alineas)
    return [a for a, _, _ in uit if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id, versie="Engelse vertaling van de tekst van 2008 (President's Office)",
        bron_url=URL, artikelen=artikelen(regels(data)), ruw=data, ruw_extensie="pdf",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(URL)
        r.raise_for_status()
        return parse(r.content, wet_id, titel=titel)
