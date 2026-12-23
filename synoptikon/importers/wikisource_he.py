"""IL: geconsolideerde Israëlische wetten uit de Hebreeuwse Wikisource, project "ספר החוקים הפתוח" (#203).

Een tweede bron: de Knesset geeft in zijn open data alleen gegevens per wet, en nevo.co.il sluit geautomatiseerd ophalen
uit in robots.txt. Wikisource houdt de geldende tekst bij onder CC BY-SA; wetteksten zelf zijn in Israël vrij van
auteursrecht (art. 6 Auteurswet 2007). robots.txt: Crawl-delay 5, alleen /wiki/<titel> (geen /w/ of /api/), 23-12-2026.

Opbouw van de pagina (`<div class="law" id="law-content">`): koppen `<h1 class="law-part">`, `<h2 class="law-section">`,
`<h3 class="law-subsection">`; per artikel `<div class="law-number" id="סעיף_12א">`, het opschrift in `law-desc` en de tekst
in `law-main`, met onderdelen als `law-number2` + `law-content2` (het cijfer is de diepte). `law-note` is een noot van de
redactie (wijzigingen, "פורסמו תקנות …") en telt niet als tekst, behalve waar het hele artikel vervallen is ("(בוטל)").
Bijlagen (`תוספת`) hebben eigen nummers en vallen weg.

`wet_id` is de paginatitel. Versie: de datum van de laatste bewerking van de pagina.
"""
from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from urllib.parse import quote

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://he.wikisource.org/wiki/"
_KOP = {"law-part": 1, "law-section": 2, "law-subsection": 3, "law-subsubsection": 4}
_LEEG = {"br", "hr", "img", "input", "link", "meta", "wbr", "source", "area", "col"}
_NUMMER = re.compile(r"^סעיף_(\d+[א-ת]*\d*(?:[-.]\d+)?)$")
_DATUM = re.compile(r'"dateModified":"(\d{4}-\d{2}-\d{2})')


def _schoon(delen: list[str]) -> str:
    return re.sub(r"\s+", " ", "".join(delen).replace("\xa0", " ")).strip()


class _Wet(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.artikelen: list[Artikel] = []
        self.niveaus: dict[int, str] = {}
        self.stapel: list[tuple[str, str]] = []  # (tag, rol)
        self.buf: dict[str, list[str]] = {}
        self.huidig: Artikel | None = None
        self.alineas: list[str] = []
        self.noten: list[str] = []
        self.merk = ""  # "(א)" dat bij de volgende alinea hoort
        self.binnen = self.klaar = False

    def _rol(self, attrs: dict) -> str:
        klassen = (attrs.get("class") or "").split()
        for k in klassen:
            if k in _KOP:
                return k
            if k in ("law-number", "law-desc", "law-note", "law-toc", "law-signatures"):
                return k
            if re.fullmatch(r"law-(number|content)\d", k):
                return k
        return ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id") == "law-content":
            self.binnen = True
        if tag in _LEEG:
            self.handle_data(" ")
            return
        rol = self._rol(a) if self.binnen and not self.klaar else ""
        self.stapel.append((tag, rol))
        if rol in _KOP or (rol == "law-number" and "id" in a):
            self._sluit()
        if rol == "law-signatures":
            self.klaar = True
        elif rol == "law-number":
            m = _NUMMER.match(a.get("id", "").replace(" ", "_"))
            if m:
                self.huidig = Artikel(nummer=m[1], tekst="", pad=" › ".join(self.niveaus[k] for k in sorted(self.niveaus)) or None)
        if rol:
            self.buf[rol] = []
        if tag in ("td", "th"):
            self.handle_data(" ")

    def handle_endtag(self, tag):
        while self.stapel:
            t, rol = self.stapel.pop()
            if rol:
                self._af(rol, _schoon(self.buf.pop(rol, [])))
            if t == tag:
                break

    def handle_data(self, data):
        if not self.binnen or self.klaar:
            return
        rol = next((r for _, r in reversed(self.stapel) if r), "")
        if rol in self.buf:
            self.buf[rol].append(data)

    def _af(self, rol: str, tekst: str) -> None:
        if rol in _KOP:
            rang = _KOP[rol]
            self.niveaus = {k: v for k, v in self.niveaus.items() if k < rang}
            if tekst and tekst != "תוכן עניינים":
                self.niveaus[rang] = tekst
        elif self.huidig is None or not tekst:
            return
        elif rol == "law-desc":
            self.huidig.opschrift = tekst
        elif rol == "law-note":
            self.noten.append(tekst)
        elif rol.startswith("law-number") and rol != "law-number":
            self.merk = f"{self.merk}{tekst} " if self.merk else f"{tekst} "
        elif rol.startswith("law-content"):
            self.alineas.append(self.merk + tekst)
            self.merk = ""

    def _sluit(self) -> None:
        a, self.huidig = self.huidig, None
        if a is not None:
            vervallen = next((n for n in self.noten if re.fullmatch(r"\((?:בוטל\w*|פקע\w*|נמחק\w*|הושמט\w*)\.?\)\.?", n)), None)
            a.tekst = "\n\n".join(self.alineas) or vervallen or ""
            if a.tekst and all(b.nummer != a.nummer for b in self.artikelen):
                self.artikelen.append(a)
        self.alineas, self.noten, self.merk = [], [], ""


def url(wet_id: str) -> str:
    return BASIS + quote(wet_id.replace(" ", "_"), safe="():,_-")


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    p = _Wet()
    p.feed(pagina)
    p.close()
    p._sluit()
    datum = _DATUM.search(pagina)
    kop = re.search(r'<h1[^>]*class="law-title[^>]*>(.*?)</h1>', pagina, re.S)
    return Geparseerd(
        wet_id=wet_id, titel=titel or (_schoon([html.unescape(re.sub(r"<[^>]+>", "", kop[1]))]) if kop else wet_id),
        versie=datum[1] if datum else "", bron_url=bron_url or url(wet_id),
        artikelen=p.artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(url(wet_id))
        if r.status_code == 403:  # Wikimedia legt in de tekst uit waarom
            raise ValueError(f"he.wikisource.org weigert (403): {' '.join(r.text.split())[:300]}")
        r.raise_for_status()
    return parse(r.content, wet_id, url(wet_id), titel)
