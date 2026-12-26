"""IE: de electronic Irish Statute Book (irishstatutebook.ie), ELI-XML per Act.

De ELI-XML (`/eli/{jaar}/act/{nr}/enacted/en/xml`) geeft de oorspronkelijk
bekendgemaakte tekst van een Act of the Oireachtas. De opbouw is:
`<metadata>` met titel en `dateofenactment`, een `<frontmatter>` (inhoudsopgave,
niet gebruiken) en een `<body>` met `<part>` › `<chapter>` › `<sect>`. Een sectie
heeft `<number>`, `<title>` en alinea's als `<p>`; tabellen staan in `<table>`
en voetnoten in `<fn>`. De bijlagen onder `<backmatter>` hebben een eigen
nummering en blijven erbuiten, net als de inhoudsopgave.

De Constitution staat niet als ELI-XML maar als één HTML-pagina
(`/eli/cons/en/html`). Die pagina heeft koppen `<h3>` (deel), `<h4>`–`<h6>`
(onderdeel of artikel) en per artikel `<p>`-alinea's; de artikelankers zijn
`article1`, `article28a`, enz.

robots.txt van www.irishstatutebook.ie vraagt `Crawl-delay: 5` en sluit alleen de
zoekpagina's uit (25-12-2026; een week eerder was er nog geen). Het
hergebruik valt onder de Oireachtas (Open Data) PSI Licence (CC BY 4.0), zie
https://www.irishstatutebook.ie/open-data.html. De Law Reform Commission biedt
Revised Acts (geconsolideerd, HTML) onder dezelfde PSI-licentie plus CC BY 4.0
voor de annotaties, maar de importer gebruikt de officiële ELI-XML van de eISB.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

XML = "https://www.irishstatutebook.ie/eli/{id}/enacted/en/xml"
WEB = "https://www.irishstatutebook.ie/eli/{id}/enacted/en/html"
CONS = "https://www.irishstatutebook.ie/eli/cons/en/html"
CONS_ID = "cons"

_TEKENS = {
    "emdash": "—",
    "endash": "–",
    "odq": "“",
    "cdq": "”",
    "osq": "‘",
    "csq": "’",
    "euro": "€",
    "pound": "£",
    "ifada": "í",
    "afada": "á",
    "ufada": "ú",
    "efada": "é",
    "ofada": "ó",
    "Ifada": "Í",
    "Afada": "Á",
    "Ufada": "Ú",
    "Efada": "É",
    "Ofada": "Ó",
}
_WEG = {"fn", "graphic", "marker"}
_MAANDEN = {
    "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
    "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12,
}


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def _tekst(el: ET.Element | None) -> str:
    """Inline tekst van een element, met de eISB-elementen voor streepjes, quotes en Ierse fada's."""
    if el is None:
        return ""
    delen: list[str] = []

    def loop(e: ET.Element) -> None:
        if e.tag not in _WEG:
            if e.tag in _TEKENS:
                delen.append(_TEKENS[e.tag])
            else:
                if e.text:
                    delen.append(e.text)
                for k in e:
                    loop(k)
        if e is not el and e.tail:
            delen.append(e.tail)

    loop(el)
    return _norm("".join(delen))


def _opschrift(el: ET.Element | None, sep: str = " ") -> str:
    """Kop van een part/chapter/sect: elke `<p>` is één regel; een streepje eruit."""
    if el is None:
        return ""
    ps = [c for c in el if c.tag == "p"]
    regels = [_tekst(p).rstrip(".") for p in (ps or [el])]
    return sep.join(r for r in regels if r)


def _tabel(el: ET.Element) -> str:
    regels = []
    for tr in el.iter("tr"):
        cellen = []
        for td in tr.findall("td"):
            cel = " ".join(t for p in td.iter("p") if (t := _tekst(p)))
            if cel:
                cellen.append(cel)
        if cellen:
            regels.append(" | ".join(cellen))
    return "\n\n".join(regels)


def _versie_uit_xml(meta: ET.Element | None) -> str:
    datum = _norm(meta.findtext("dateofenactment") or "") if meta is not None else ""
    if len(datum) == 8 and datum.isdigit():
        return f"oorspronkelijke tekst ({datum[:4]}-{datum[4:6]}-{datum[6:8]})"
    return "oorspronkelijke tekst"


def _parse_act(data: bytes, wet_id: str, bron_url: str | None, titel: str | None, versie: str | None) -> Geparseerd:
    root = ET.fromstring(data)
    meta = root.find("metadata")
    titel_uit = titel or _tekst(meta.find("title")) or wet_id
    artikelen: list[Artikel] = []

    def verwerk_sect(s: ET.Element, pad: str | None) -> None:
        nummer = _norm(s.findtext("number") or "").rstrip(".")
        if not nummer:
            return
        opschrift = _opschrift(s.find("title")).rstrip(".") or None
        blokken: list[str] = []
        for c in s:
            if c.tag == "p":
                if t := _tekst(c):
                    blokken.append(t)
            elif c.tag == "table":
                if t := _tabel(c):
                    blokken.append(t)
        if blokken:
            # De eerste alinea begint in de ELI-XML met het sectienummer ("10. (1) …" of "1.—(1) …").
            m = re.match(rf"^{re.escape(nummer)}\.?\s*(?:—\s*)?", blokken[0])
            if m:
                blokken[0] = blokken[0][m.end() :].strip()
        artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(b for b in blokken if b), opschrift=opschrift, pad=pad))

    def verwerk_deel(el: ET.Element, pad: list[str]) -> None:
        cross: str | None = None
        for c in el:
            if c.tag == "sect":
                verwerk_sect(c, " › ".join(p for p in (*pad, cross) if p) or None)
            elif c.tag in ("part", "chapter"):
                kop = _opschrift(c.find("title"), " · ")
                cross = None
                verwerk_deel(c, [*pad, kop] if kop else pad)
            elif c.tag == "p":
                if t := _norm(_tekst(c)):
                    cross = t

    body = root.find("body")
    if body is not None:
        verwerk_deel(body, [])

    return Geparseerd(
        wet_id=wet_id,
        titel=titel_uit,
        versie=versie or _versie_uit_xml(meta),
        bron_url=bron_url or WEB.format(id=wet_id),
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="xml",
    )


class _Grondwet(HTMLParser):
    """De Constitution-pagina: koppen `<h3>` (deel), `<h4>`–`<h6>` (onderdeel of artikel), alinea's `<p>`."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.bezig = False
        self.artikelen: list[Artikel] = []
        self.koppen: dict[int, str] = {}
        self.huidig: Artikel | None = None
        self._kop: str | None = None
        self._kop_tekst: list[str] = []
        self._kop_anker: str | None = None
        self._in_p = False
        self._p_tekst: list[str] = []

    def _sluit_artikel(self) -> None:
        self.huidig = None

    @staticmethod
    def _nummer(anker: str | None, tekst: str) -> str | None:
        if anker:
            m = re.fullmatch(r"article(\d+)([a-z]?)", anker.strip(), re.I)
            if m:
                return f"{int(m.group(1))}{m.group(2).upper()}"
        m = re.fullmatch(r"ARTICLE\s+(\d+)([A-Z]?)", tekst.strip(), re.I)
        if m:
            return f"{int(m.group(1))}{m.group(2).upper()}"
        return None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._kop, self._kop_tekst, self._kop_anker = tag, [], None
            return
        if self._kop is not None:
            if tag == "a" and a.get("name"):
                self._kop_anker = a["name"]
            return
        if not self.bezig:
            return
        if tag == "p":
            self._in_p, self._p_tekst = True, []
        elif tag == "br" and self._in_p:
            self._p_tekst.append(" ")

    def handle_startendtag(self, tag, attrs):
        if tag == "br" and self._in_p:
            self._p_tekst.append(" ")

    def handle_endtag(self, tag):
        if self._kop == tag:
            tekst = _norm("".join(self._kop_tekst))
            anker = self._kop_anker
            self._kop = None
            if tag == "h2":
                if tekst == "CONSTITUTION OF IRELAND":
                    self.bezig = True
                    self.koppen = {}
                    self._sluit_artikel()
                elif tekst.upper() == "INDEX":
                    self.bezig = False
                    self._sluit_artikel()
                return
            if not self.bezig:
                return
            nummer = self._nummer(anker, tekst)
            if nummer is not None and (tag != "h3" or (anker or "").startswith("article")):
                self._sluit_artikel()
                pad = " › ".join(self.koppen[n] for n in sorted(self.koppen)) or None
                self.huidig = Artikel(nummer=nummer, tekst="", opschrift=None, pad=pad)
                self.artikelen.append(self.huidig)
                return
            if tekst and tag in ("h3", "h4", "h5", "h6"):
                niveau = int(tag[1])
                self.koppen = {n: k for n, k in self.koppen.items() if n < niveau}
                self.koppen[niveau] = tekst
            return
        if tag == "p" and self._in_p:
            tekst = _norm("".join(self._p_tekst))
            self._in_p, self._p_tekst = False, []
            if tekst and self.huidig is not None:
                self.huidig.tekst = f"{self.huidig.tekst}\n\n{tekst}".strip() if self.huidig.tekst else tekst

    def handle_data(self, data):
        if self._kop is not None:
            self._kop_tekst.append(data)
        elif self._in_p:
            self._p_tekst.append(data)


def _datum_grondwet(html: str) -> str:
    m = re.search(r"Enacted by the People\s+(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+),\s*(\d{4})", html)
    if not m:
        return "1937-07-01"
    dag, maand, jaar = m.groups()
    return f"{int(jaar):04d}-{_MAANDEN.get(maand, 7):02d}-{int(dag):02d}"


def _parse_constitution(data: bytes, wet_id: str, bron_url: str | None, titel: str | None, versie: str | None) -> Geparseerd:
    html = data.decode("utf-8", "replace")
    p = _Grondwet()
    p.feed(html)
    p.close()
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or "Constitution of Ireland (Bunreacht na hÉireann)",
        versie=versie or _datum_grondwet(html),
        bron_url=bron_url or CONS,
        artikelen=p.artikelen,
        ruw=data,
        ruw_extensie="html",
    )


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    if wet_id == CONS_ID or data.lstrip()[:15].lower().startswith((b"<!doctype html", b"<html")):
        return _parse_constitution(data, wet_id, bron_url, titel, versie)
    return _parse_act(data, wet_id, bron_url, titel, versie)


def _haal(url: str) -> bytes:
    """Eén document; aparte netwerkgrens zodat `haal_op` zonder netwerk te testen is."""
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    if wet_id == CONS_ID:
        url = CONS
    else:
        url = XML.format(id=wet_id.strip("/"))
    return parse(_haal(url), wet_id, titel=titel)
