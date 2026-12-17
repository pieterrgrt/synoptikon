"""UNIDROIT: verdragen en protocollen met tekst op unidroit.org (WordPress/WPBakery).

`https://www.unidroit.org/instruments/<pad>/`. robots.txt verbiedt alleen /wp-admin/ (nagekeken 17-12-2026).
De tekst staat binnen `<div class="… wh-content-inner">`; alles daarbuiten (menu's, kop, voet, zijbalk) valt weg.
Binnen dat blok is elke `<p>` een alinea. Een `<p>` die met "Article …" begint opent een artikel (het nummer
zoals het er staat, het opschrift na een streepje als dat er is); een `<p>` die met "CHAPTER"/"Chapter" begint is
het pad van de artikelen erna. Alles vóór het eerste artikel valt weg; bij "ANNEX"/"Annex" stopt de tekst (bijlage
valt weg). De titel komt uit het register, niet uit de pagina (de `<h1>` is vaak alleen "CONVENTION").
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.unidroit.org/instruments/"
PADEN: dict[str, str] = {
    "cultural-1995": "cultural-property/1995-convention",
    "factoring": "factoring/convention",
    "leasing": "leasing/convention",
    "geneva-2009": "capital-markets/geneva-convention",
    "cape-town": "security-interests/cape-town-convention",
    "aircraft": "security-interests/aircraft-protocol",
    "rail": "security-interests/rail-protocol",
    "space": "security-interests/space-protocol",
    "mac": "security-interests/mac-protocol",
    "ulis-1964": "international-sales/ulis-1964",
    "ulfc-1964": "international-sales/ulfc-1964",
    "ccv": "transport/ccv",
}
VERSIES: dict[str, str] = {
    "cultural-1995": "1995-06-24",
    "factoring": "1988-05-28",
    "leasing": "1988-05-28",
    "geneva-2009": "2009-10-09",
    "cape-town": "2001-11-16",
    "aircraft": "2001-11-16",
    "rail": "2007-02-23",
    "space": "2012-03-09",
    "mac": "2019-11-22",
    "ulis-1964": "1964-07-01",
    "ulfc-1964": "1964-07-01",
    "ccv": "1970-04-23",
}

_ARTIKEL = re.compile(r"^Article\s+([0-9]+[a-z]?|[IVXLC]+)\s*(?:[—–-]\s*(.+))?$")
_BIJLAGE = re.compile(r"^(?:ANNEX|Annex|A n n e x)\b")


def _url(wet_id: str) -> str:
    return f"{BASIS}{PADEN[wet_id]}/"


class _Unidroit(HTMLParser):
    """De HTML van een UNIDROIT-pagina: alleen de `<p>`-alinea's binnen `wh-content-inner`."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.artikelen: list[Artikel] = []
        self._diepte = 0  # diepte binnen wh-content-inner
        self._in_p = False
        self._buf: list[str] = []
        self._pad: str | None = None
        self._huidig: Artikel | None = None
        self._alineas: list[str] = []
        self._stop = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "div":
            if self._diepte:
                self._diepte += 1
            elif "wh-content-inner" in (a.get("class") or "").split():
                self._diepte = 1
        elif self._diepte and tag == "p":
            self._in_p = True
            self._buf = []
        elif self._diepte and tag == "br" and self._in_p:
            self._buf.append(" ")

    def handle_endtag(self, tag):
        if tag == "div":
            if self._diepte == 1:
                self._sluit()
                self._diepte = 0
            elif self._diepte > 1:
                self._diepte -= 1
        elif tag == "p" and self._in_p:
            self._in_p = False
            self._verwerk("".join(self._buf))

    def handle_data(self, data):
        if self._in_p:
            self._buf.append(data)

    def _verwerk(self, ruw: str) -> None:
        if self._stop:
            return
        t = re.sub(r"\s+", " ", ruw.replace("\xa0", " ")).strip()
        if not t:
            return
        m = _ARTIKEL.match(t)
        if m:
            self._sluit()
            self._huidig = Artikel(nummer=m.group(1), tekst="", opschrift=(m.group(2) or "").strip() or None, pad=self._pad)
            return
        if t.startswith(("CHAPTER", "Chapter")) and len(t) <= 150:
            self._pad = t.replace("&#8211;", "–")
            return
        if _BIJLAGE.match(t):
            self._sluit()
            self._stop = True
            return
        if self._huidig is not None:
            self._alineas.append(t)

    def _sluit(self) -> None:
        if self._huidig is not None:
            self._huidig.tekst = "\n\n".join(self._alineas)
            self.artikelen.append(self._huidig)
        self._huidig, self._alineas = None, []


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    p = _Unidroit()
    p.feed(data.decode("utf-8", "replace"))
    p.close()
    p._sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=VERSIES.get(wet_id, "onbekend"),
                      bron_url=bron_url or (_url(wet_id) if wet_id in PADEN else None), artikelen=p.artikelen,
                      ruw=data, ruw_extensie="html", stijl="Art")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = _url(wet_id)
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
