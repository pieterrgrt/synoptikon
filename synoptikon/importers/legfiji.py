"""FJ: Laws of Fiji (laws.gov.fj), geconsolideerde wetten via de open API van de site (#317).

``/api/get_act_by_id/<id>`` geeft de inhoudsopgave (delen en afdelingen met per sectie een ``LegalId``) en
``/api/retrieve_html/<LegalId>`` de HTML van één sectie. Er is dus één verzoek per sectie.
De grondwet van 2013 geeft ``/api/retrieve_constitution`` als pdf (base64).
Geen robots.txt (de site geeft daar de app-pagina, 23-12-2026).
"""
from __future__ import annotations

import base64
import json
import re
from html.parser import HTMLParser

from . import Artikel, Geparseerd, pdftekst
from .http import client

API = "https://laws.gov.fj/api"
_SECTIE = re.compile(r"^\[[^\]]*\]\s*s\s+(\d+[A-Z]{0,3})\b\s*(.*)$")
_BEREIK = re.compile(r"\s*\[s{1,2}[^\]]*\]\s*$")


class _Tekst(HTMLParser):
    """De tekst van een sectie zonder haar opschrift; elk blok een eigen alinea, tabellen per rij."""

    def __init__(self) -> None:
        super().__init__()
        self.stukken: list[str] = []
        self._kop = 0

    def handle_starttag(self, tag, attrs):
        if tag == "h3":
            self._kop += 1
        elif tag in ("div", "p", "tr", "li", "table"):
            self.stukken.append("\n")
        elif tag == "td":
            self.stukken.append(" ")

    def handle_endtag(self, tag):
        if tag == "h3":
            self._kop -= 1
        elif tag in ("div", "p", "tr"):
            self.stukken.append("\n")

    def handle_data(self, data):
        if not self._kop:
            self.stukken.append(data)


def _tekst(html: str) -> str:
    p = _Tekst()
    p.feed(html)
    p.close()
    regels = (re.sub(r"\s+", " ", r).strip() for r in "".join(p.stukken).split("\n"))
    return "\n\n".join(r for r in regels if r)


def secties(act: dict) -> list[tuple[str, str, str | None, str | None]]:
    """(LegalId, nummer, opschrift, pad) van elke geldende sectie, in de volgorde van de inhoudsopgave."""
    uit: list[tuple[str, str, str | None, str | None]] = []

    def loop(knoop: dict, pad: tuple[str, ...]) -> None:
        if knoop.get("IsRepealed") == "true":
            return
        titel = (knoop.get("Title") or "").strip()
        m = _SECTIE.match(titel)
        if m:
            uit.append((knoop["LegalId"], m.group(1), m.group(2).strip() or None, " › ".join(pad) or None))
            return
        onder = knoop.get("SectionData") or []
        for kind in onder:
            loop(kind, (*pad, _BEREIK.sub("", titel)) if titel else pad)

    for wortel in act["Sections"]:
        # de wortel is de wet zelf: haar titel hoort niet in het pad
        for kind in wortel.get("SectionData") or []:
            loop(kind, ())
    return uit


_GRONDWET_KOP = re.compile(r"^\s{0,2}(\d{1,3})\.\s*(?:—)?\s*(?=\(1\)|[A-Z])(.*)$")
_HOOFDSTUK = re.compile(r"^(CHAPTER|PART|Part)\s+([0-9A-Z]+)\s*—\s*(.*)$")


def grondwet(regels: list[str]) -> list[Artikel]:
    """Secties van de grondwet: "8. Every person …" of "131.—(1) …", met het opschrift op de regel erboven."""
    # de eerste "CHAPTER 1" staat in de inhoudsopgave; het wetboek begint bij de laatste
    begin = max((i for i, r in enumerate(regels) if r.startswith("CHAPTER 1—")), default=0)
    uit: list[tuple[Artikel, list[str]]] = []
    niveaus: dict[str, str] = {}
    vorige = 0
    for regel in regels[begin:]:
        regel = regel.strip()
        if not regel or regel.isdigit():
            continue
        if regel.startswith("SCHEDULE"):
            break
        h = _HOOFDSTUK.match(regel)
        if h:
            if h.group(1) == "CHAPTER":
                niveaus.clear()
            niveaus[h.group(1).upper()] = f"{h.group(1).upper()} {h.group(2)} {h.group(3)}".strip()
            continue
        kop = _GRONDWET_KOP.match(regel)
        if kop and vorige < int(kop.group(1)) <= vorige + 3:
            vorige = int(kop.group(1))
            opschrift = uit[-1][1].pop() if uit and uit[-1][1] else None
            if not uit:
                opschrift = None
            uit.append((Artikel(nummer=str(vorige), opschrift=opschrift, tekst="",
                                pad=" › ".join(niveaus.values()) or None), [kop.group(2)]))
        elif uit:
            uit[-1][1].append(regel)
    for artikel, tekstregels in uit:
        tekst = ""
        for regel in tekstregels:
            tekst += ("\n\n" if re.match(r"^\((?:\d+|[a-z]+)\)", regel) else " ") + regel
        artikel.tekst = re.sub(r"[ \t]+", " ", tekst).strip()
    return [a for a, _ in uit if a.tekst]


def _parse_grondwet(data: bytes, titel: str | None) -> Geparseerd:
    regels = [r for pagina in pdftekst.regels(data) for r in pagina]
    return Geparseerd(
        wet_id="constitution", titel=titel or "Constitution of the Republic of Fiji", versie="tekst van 2013",
        bron_url=f"{API}/retrieve_constitution", artikelen=grondwet(regels), ruw=data, ruw_extensie="pdf",
    )


def parse(data: bytes, wet_id: str, titel: str | None = None, lijst: str | None = None) -> Geparseerd:
    """`lijst`: de `LastUpdated` uit `get_all_acts` (#571); hij komt in de versie, zodat een nieuwere datum de wet opnieuw ophaalt."""
    if wet_id == "constitution":
        return _parse_grondwet(data, titel)
    bundel = json.loads(data)
    artikelen, bijgewerkt = [], ""
    for legal_id, nummer, opschrift, pad in secties(bundel["act"]):
        sectie = bundel["secties"].get(legal_id)
        if not sectie:
            continue
        bijgewerkt = bijgewerkt or sectie.get("act_last_updated") or ""
        tekst = _tekst(sectie["section_html"])
        if tekst:
            artikelen.append(Artikel(nummer=nummer, opschrift=opschrift, tekst=tekst, pad=pad))
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or bundel["act"].get("ActName") or wet_id,
        versie=(f"bijgewerkt {bijgewerkt}" if bijgewerkt else "geldende tekst") + (f"; lijst: {lijst}" if lijst else ""),
        bron_url=f"{API}/get_act_by_id/{wet_id}",
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="json",
    )


def haal_op(wet_id: str, titel: str | None = None, lijst: str | None = None) -> Geparseerd:
    with client(timeout=60.0) as c:
        if wet_id == "constitution":
            r = c.get(f"{API}/retrieve_constitution")
            r.raise_for_status()
            antwoord = r.json()
            antwoord = antwoord[0] if isinstance(antwoord, list) else antwoord
            return parse(base64.b64decode(antwoord["English_PDFFile"]), wet_id, titel=titel)
        r = c.get(f"{API}/get_act_by_id/{wet_id}")
        r.raise_for_status()
        act = r.json()[0]
        gevonden = {}
        for legal_id, *_ in secties(act):
            r = c.get(f"{API}/retrieve_html/{legal_id}")
            if r.status_code == 404:  # in de inhoudsopgave, maar zonder tekst
                continue
            r.raise_for_status()
            gevonden[legal_id] = r.json()
    data = json.dumps({"act": act, "secties": gevonden}, ensure_ascii=False).encode()
    return parse(data, wet_id, titel=titel, lijst=lijst)
