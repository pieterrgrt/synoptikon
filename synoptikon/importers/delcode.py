"""US-DE: Delaware Code (delcode.delaware.gov), de officiële online tekst van de Delaware General Assembly.

Id = `<titel>/<hoofdstuk>`, bijvoorbeeld `8/1` (Title 8, Chapter 1: General Corporation Law); een hoofdstuk dat de site
naast een ander zet met een eigen adres houdt zijn achtervoegsel, zoals `6/12_1` (Title 6, Chapter 12: False Claims Act,
naast `6/12`, UCC Article 12). Per hoofdstuk staat er op `title8/c001/index.html` een lijst met subhoofdstukken
(`sc01/index.html` …); heeft het hoofdstuk er geen, dan staan de sections op de hoofdstukpagina zelf. Een section is
`<div class="Section">` met `<div class="SectionHead" id="101">` (“§ 101. Opschrift.”) en daarna
`<p class="subsection|indent-2|indent-3">`. De bronvermelding na de laatste alinea
(“8 Del. C. 1953, § 101; 56 Del. Laws, c. 50 …”) is losse tekst en valt weg. De koppen komen uit `#TitleHead`
(`h1` titel, `h3` hoofdstuk, `h4` subhoofdstuk). `versie` is de datum van ophalen: de site noemt geen consolidatiedatum.

robots.txt bestaat niet (404, 21-12-2026 en 02-01-2027); de site is een open publicatie van de staat, met een eigen tekst
“Authenticated PDF” per titel. Tussen twee verzoeken geldt de standaard pauze van `importers/http.py`.
"""
from __future__ import annotations

import re
from datetime import date
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://delcode.delaware.gov"
_INSPRINGEN = {"indent-2": 1, "indent-3": 2, "indent-4": 3}


def _hoofdstukpad(wet_id: str) -> str:
    """`8/1` → `title8/c001`, `6/2A` → `title6/c002A`, `6/12_1` → `title6/c012_1`."""
    t, h = wet_id.split("/")
    m = re.fullmatch(r"(\d+)([A-Za-z]*)(_\d+)?", h)
    if not t.isdigit() or not m:
        raise ValueError(f"ongeldig Delaware-id {wet_id!r} (verwacht <titel>/<hoofdstuk>, bijv. 8/1 of 6/2A)")
    return f"title{int(t)}/c{int(m.group(1)):03d}{m.group(2).upper()}{m.group(3) or ''}"


def _schoon(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\xa0", " ").replace("\u200b", "")).strip()


class _Hoofdstuk(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.artikelen: list[Artikel] = []
        self.titel = ""
        self.hoofdstuk = ""
        self.sub = ""
        self.links: list[str] = []
        self._in: str | None = None
        self._buf: list[str] = []
        self._nr: str | None = None
        self._regels: list[str] = []
        self._opschrift: str | None = None
        self._klasse = ""
        self._head = False

    def _sluit_artikel(self) -> None:
        if self._nr:
            pad = " › ".join(x for x in (self.hoofdstuk, self.sub) if x) or None
            self.artikelen.append(Artikel(nummer=self._nr, tekst="\n\n".join(self._regels) or "(repealed)",
                                          opschrift=self._opschrift, pad=pad))
        self._nr, self._regels, self._opschrift = None, [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        klasse = a.get("class") or ""
        if tag == "a" and re.search(r"/sc\d+/index\.html$", a.get("href") or ""):
            self.links.append(re.sub(r"^(\.\./)+", "", a["href"]))
        elif tag == "div" and a.get("id") == "TitleHead":
            self._head = True
        elif tag in ("h1", "h3", "h4") and self._head:
            self._in, self._buf = tag, []
        elif tag == "div" and klasse == "SectionHead":
            self._sluit_artikel()
            self._in, self._buf, self._nr = "kop", [], a.get("id")
        elif tag == "p" and self._nr is not None:
            self._in, self._buf, self._klasse = "p", [], klasse

    def handle_endtag(self, tag):
        if tag in ("h1", "h3", "h4") and self._in == tag:
            t = _schoon("".join(self._buf))
            if tag == "h1":
                self.titel = t
            elif tag == "h3":
                self.hoofdstuk, self.sub = t, ""
            else:
                self.sub = t
            self._in = None
        elif tag == "div" and self._in == "kop":
            t = _schoon("".join(self._buf))
            m = re.match(r"§\s*\S+?\.\s*(.*)$", t)
            self._opschrift = (m.group(1) if m else t).rstrip(".") or None
            self._in = None
        elif tag == "p" and self._in == "p":
            t = _schoon("".join(self._buf))
            if t:
                self._regels.append("    " * _INSPRINGEN.get(self._klasse, 0) + t)
            self._in = None

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)

    def close(self) -> None:
        super().close()
        self._sluit_artikel()


def parse_hoofdstuk(html: str) -> _Hoofdstuk:
    p = _Hoofdstuk()
    p.feed(html)
    p.close()
    return p


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    """Eén pagina (hoofdstuk of subhoofdstuk) met sections."""
    p = parse_hoofdstuk(data.decode("utf-8", "replace"))
    return Geparseerd(wet_id=wet_id, titel=titel or f"{p.titel} · {p.hoofdstuk}".strip(" ·") or f"Delaware Code {wet_id}",
                      versie=date.today().isoformat(), bron_url=bron_url or f"{BASIS}/{_hoofdstukpad(wet_id)}/index.html",
                      artikelen=p.artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = f"{BASIS}/{_hoofdstukpad(wet_id)}/index.html"
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
        eerste = parse_hoofdstuk(r.content.decode("utf-8", "replace"))
        if not eerste.links:
            return parse(r.content, wet_id, url, titel)
        artikelen: list[Artikel] = []
        ruw: list[bytes] = [r.content]
        for link in dict.fromkeys(eerste.links):
            rr = c.get(f"{BASIS}/{link}")
            rr.raise_for_status()
            ruw.append(rr.content)
            artikelen += parse_hoofdstuk(rr.content.decode("utf-8", "replace")).artikelen
    if not artikelen:
        raise RuntimeError(f"Delaware Code {wet_id}: geen sections gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or f"{eerste.titel} · {eerste.hoofdstuk}", versie=date.today().isoformat(),
                      bron_url=url, artikelen=artikelen, ruw=b"\n<!-- pagina -->\n".join(ruw), ruw_extensie="html")
