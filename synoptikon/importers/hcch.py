"""HCCH: de verdragen van de Haagse Conferentie voor Internationaal Privaatrecht (hcch.net).

De Engelse tekst van elk verdrag staat op
`https://www.hcch.net/en/instruments/conventions/full-text/?cid={cid}`. De pagina is HTML met een <h2> als
"37: Convention of 30 June 2005 on Choice of Court Agreements" (nummer vóór de dubbele punt, daarna de volle
titel), daaronder de preambule, dan de artikelen en tot slot de ondertekeningsregel ("Done at …").

Opbouw van de tekst: hoofdstukken zijn gecentreerde alinea's (vaak in small-caps, bijv. "chapter i - scope and
definitions"), artikelen zijn gecentreerde alinea's "Article 2 <br /> Exclusions from scope" (soms zonder opschrift,
zoals bij de Apostille-conventie). De tekst van een artikel loopt tot de volgende Article-alinea of het volgende
kopje: elke <p> (ook binnen <blockquote>) is een eigen alinea, een <br /> binnen een alinea is een nieuwe regel.
De preambule (vóór Article 1) en het slot (ondertekening, "Done at …") vallen weg.

`lijst()` haalt de lijstpagina op en volgt de specialised-sections-pagina's één keer om alle full-text-cids te
vinden; de oude verdragen van vóór 1951 en de Principles van 2015 tellen niet mee. `versie` is de datum uit de
titel ("30 June 2005" → 2005-06-30); zonder datum "onbekend".
"""
from __future__ import annotations

import re
from datetime import date
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

URL = "https://www.hcch.net/en/instruments/conventions/full-text/?cid={cid}"
LIJST = "https://www.hcch.net/en/instruments/conventions"
SECTIE = "https://www.hcch.net/en/instruments/conventions/specialised-sections/"

_MAANDEN = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_DATUM = re.compile(r"\b(\d{1,2})\s+(" + "|".join(_MAANDEN) + r")\s+(\d{4})\b", re.I)
_ART = re.compile(r"^Article\s+([0-9A-Za-z.\-]+)\s*(.*)$", re.I)
_KOP = re.compile(r"^(?:chapter|part|title|section|annex)\b|^[IVXLC]+\.\s", re.I)
_TITEL = re.compile(r"^\s*(\d+)\s*:\s*(.+?)\s*$", re.S)


def _versie_uit_titel(titel: str) -> str:
    m = _DATUM.search(titel)
    if not m:
        return "onbekend"
    try:
        return date(int(m.group(3)), _MAANDEN[m.group(2).lower()], int(m.group(1))).isoformat()
    except ValueError:
        return "onbekend"


class _Lezer(HTMLParser):
    """Leest de titel (<h2>) en de artikelen met hun hoofdstukken uit de full-text-pagina."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.titel: str | None = None
        self.artikelen: list[Artikel] = []
        self._h2: list[str] | None = None
        self._p: list[str] | None = None
        self._align = ""
        self._hoofdstuk: str | None = None
        self._huidig: Artikel | None = None
        self._paragrafen: list[str] = []
        self._klaar = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "footer" or (tag == "div" and a.get("id") == "sidebar"):
            self._klaar = True
            return
        if self._klaar:
            return
        if tag == "h2" and self.titel is None and self._h2 is None:
            self._h2 = []
        elif tag == "p" and self._p is None:
            self._p, self._align = [], (a.get("align") or "").lower()
        elif tag == "br" and self._p is not None:
            self._p.append("\n")

    def handle_endtag(self, tag):
        if self._klaar:
            return
        if tag == "h2" and self._h2 is not None:
            self.titel = re.sub(r"\s+", " ", "".join(self._h2)).strip() or None
            self._h2 = None
        elif tag == "p" and self._p is not None:
            self._verwerk_p()
            self._p = None

    def handle_data(self, data):
        if self._klaar:
            return
        if self._h2 is not None:
            self._h2.append(data)
        if self._p is not None:
            self._p.append(data)

    def _sluit_artikel(self) -> None:
        if self._huidig is not None:
            self._huidig.tekst = "\n\n".join(self._paragrafen)
            self.artikelen.append(self._huidig)
            self._huidig, self._paragrafen = None, []

    def _nieuw_artikel(self, nummer: str, opschrift: str | None) -> None:
        self._sluit_artikel()
        self._huidig = Artikel(nummer=nummer, tekst="", opschrift=opschrift, pad=self._hoofdstuk)
        self._paragrafen = []

    def _voeg_tekst(self, tekst: str) -> None:
        if self._huidig is None:
            return
        if re.match(r"^(?:in witness whereof|done at)\b", tekst, re.I):
            if tekst[:7].lower() == "done at":
                self._sluit_artikel()
                self._klaar = True
            return
        self._paragrafen.append(tekst)

    def _verwerk_p(self) -> None:
        assert self._p is not None
        regels = [re.sub(r"\s+", " ", r.replace("\xa0", " ")).strip() for r in "".join(self._p).split("\n")]
        regels = [r for r in regels if r]
        if not regels or self._klaar:
            return
        if self._align == "center":
            # Een artikelkop staat gecentreerd; soms plakt er tekst vóór de kop in dezelfde alinea (oudere
            # verdragen), dan is dat nog de laatste alinea van het vorige artikel.
            for i, regel in enumerate(regels):
                m = _ART.match(regel)
                if m:
                    if i:
                        self._voeg_tekst("\n".join(regels[:i]))
                    rest = " ".join(x for x in (m.group(2).strip(), *regels[i + 1:]) if x).strip()
                    self._nieuw_artikel(m.group(1), rest or None)
                    return
            kop = " ".join(regels)
            if _KOP.match(kop):
                self._sluit_artikel()
                self._hoofdstuk = kop.upper()
                return
        self._voeg_tekst("\n".join(regels))


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    lezer = _Lezer()
    lezer.feed(data.decode("utf-8", "replace"))
    lezer.close()
    lezer._sluit_artikel()
    nummer: str | None = None
    volle_titel = lezer.titel or titel or wet_id
    m = _TITEL.match(volle_titel)
    if m:
        nummer, volle_titel = m.group(1), re.sub(r"\s+", " ", m.group(2)).strip()
    return Geparseerd(wet_id=wet_id, titel=volle_titel, versie=_versie_uit_titel(volle_titel),
                      bron_url=bron_url or URL.format(cid=wet_id), artikelen=lezer.artikelen,
                      ruw=data, ruw_extensie="html", afkorting=f"HCCH {nummer}" if nummer else None, stijl="Art")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(URL.format(cid=wet_id))
        r.raise_for_status()
    return parse(r.content, wet_id, URL.format(cid=wet_id), titel)


def _links(html: str) -> list[str]:
    return re.findall(r'href=["\']([^"\']+)["\']', html, re.I)


def lijst() -> set[str]:
    """Alle cids van verdragen en protocollen op hcch.net (zonder de oude verdragen van vóór 1951 en de Principles)."""
    uit: set[str] = set()
    secties: list[str] = []
    gezien: set[str] = set()
    with client(timeout=120.0) as c:
        r = c.get(LIJST)
        r.raise_for_status()
        for href in _links(r.text):
            m = re.search(r"full-text/\?cid=(\d+)", href)
            if m:
                uit.add(m.group(1))
                continue
            m = re.search(r"/en/instruments/conventions/specialised-sections/([A-Za-z0-9_-]+)", href)
            if m and m.group(1) not in gezien:
                gezien.add(m.group(1))
                # De 2015 Principles on Choice of Law zijn geen verdrag of protocol.
                if m.group(1) != "choice-of-law-principles":
                    secties.append(m.group(1))
        for naam in secties:
            r = c.get(SECTIE + naam)
            r.raise_for_status()
            for href in _links(r.text):
                m = re.search(r"full-text/\?cid=(\d+)", href)
                if m:
                    uit.add(m.group(1))
                    break
    return uit
