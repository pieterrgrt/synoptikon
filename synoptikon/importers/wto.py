"""WTO: de juridische teksten op wto.org (Engels, HTML per overeenkomst).

`https://www.wto.org/english/docs_e/legal_e/{id}_e.htm`. De pagina heeft de titel in de tweede `<h1>` (de eerste is
"WORLD TRADE ORGANIZATION") en de inhoud in `<div class="mainDiv">`. Daarin staan de artikelen in `<div class="centerCol">`;
de navigatie (`<div class="leftCol">`) en alles buiten `mainDiv` vallen weg.

Elk artikel begint bij `<a name="art<n>"></a>` gevolgd door `<h2 …>Article 2</h2>` (GATT 1947 gebruikt Romeinse cijfers:
`Article II`) en vaak een gecentreerde `<p …>` met het opschrift. `<p class="lead">`-kopjes worden het pad van de
artikelen erna. De tekst loopt tot het volgende artikel; elke `<p>`, `<li>` en tabelrij (`<tr>`) is een eigen alinea.
Wat na het laatste artikel komt (bijlagen, toelichtingen) valt weg.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

URL = "https://www.wto.org/english/docs_e/legal_e/{id}_e.htm"
VERSIES = {"gatt47": "1947-10-30", "tfa": "2014-11-27", "gpa": "2012-03-30"}
STANDAARD_VERSIE = "1994-04-15"  # Marrakesh
_ARTIKEL = re.compile(r"Article\s+(\d+|[IVXLCDM]+(?:\s+bis)?)")
_KOP = re.compile(r"art\d+(?:_bis)?")


def _schoon(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ").replace("\u200b", "")).strip()


class _Wto(HTMLParser):
    """Leest de hoofdtekst van één WTO-overeenkomstepagina."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.artikelen: list[Artikel] = []
        self.h1_teksten: list[str] = []
        self._div = 0
        self._main: int | None = None  # diepte van div.mainDiv
        self._skip: int | None = None  # diepte van div.leftCol/rightCol
        self._h1: list[str] | None = None
        self._h2: list[str] | None = None
        self._blok: str | None = None  # lead · opschrift · p · tr · li
        self._buf: list[str] = []
        self._art: Artikel | None = None
        self._paras: list[str] = []
        self._body = False
        self._pad: str | None = None

    def _in_main(self) -> bool:
        return self._main is not None and (self._skip is None or self._div < self._skip)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        klasse = a.get("class") or ""
        tokens = set(klasse.split())
        if tag == "div":
            self._div += 1
            if self._main is None and "mainDiv" in tokens:
                self._main = self._div
            elif self._in_main() and self._skip is None and ({"leftCol", "rightCol"} & tokens):
                self._skip = self._div
            return
        if tag == "h1":
            if self._in_main():
                self._eindig()
            elif self._main is None:
                self._h1 = []
            return
        if tag == "h2":
            if self._in_main():
                self._eindig()
                self._h2 = []
            return
        if not self._in_main():
            return
        if tag == "a":
            naam = a.get("name") or ""
            if _KOP.fullmatch(naam):
                self._eindig()
        elif tag == "p":
            self._sluit_blok()
            if "lead" in tokens:
                self._blok, self._buf = "lead", []
            elif self._art is not None and not self._body and "center" in tokens:
                self._blok, self._buf = "opschrift", []
            elif self._art is not None:
                self._blok, self._buf = "p", []
                self._body = True
        elif tag == "tr":
            self._sluit_blok()
            if self._art is not None:
                self._blok, self._buf = "tr", []
                self._body = True
        elif tag == "li":
            self._sluit_blok()
            if self._art is not None:
                self._blok, self._buf = "li", []
                self._body = True
        elif tag in ("td", "th"):
            if self._blok is not None:
                self._buf.append(" ")
        elif tag == "br":
            if self._blok is not None:
                self._buf.append(" ")

    def handle_endtag(self, tag):
        if tag == "div":
            if self._skip is not None and self._div == self._skip:
                self._skip = None
            self._div -= 1
            if self._main is not None and self._div < self._main:
                self._eindig()
                self._main = None
            return
        if tag == "h1":
            if self._h1 is not None:
                self.h1_teksten.append(_schoon("".join(self._h1)))
                self._h1 = None
            return
        if tag == "h2":
            if self._h2 is not None:
                tekst = _schoon("".join(self._h2))
                self._h2 = None
                m = _ARTIKEL.match(tekst)
                if m:
                    self._art = Artikel(nummer=m.group(1), tekst="", opschrift=None, pad=self._pad)
                    self._paras, self._body = [], False
            return
        if not self._in_main():
            return
        if tag == "p" and self._blok in ("lead", "opschrift", "p"):
            self._sluit_blok()
        elif tag == "tr" and self._blok == "tr":
            self._sluit_blok()
        elif tag == "li" and self._blok == "li":
            self._sluit_blok()
        elif tag in ("td", "th") and self._blok is not None:
            self._buf.append(" ")

    def handle_data(self, data):
        if self._h1 is not None:
            self._h1.append(data)
        elif self._h2 is not None:
            self._h2.append(data)
        elif self._in_main() and self._blok is not None:
            self._buf.append(data)

    def _sluit_blok(self) -> None:
        if self._blok is None:
            return
        tekst = _schoon("".join(self._buf))
        if self._blok == "lead":
            if tekst:
                self._pad = tekst
        elif self._blok == "opschrift":
            if self._art is not None:
                self._art.opschrift = tekst or None
            self._body = True
        elif tekst and self._art is not None:
            self._paras.append(tekst)
        self._blok, self._buf = None, []

    def _eindig(self) -> None:
        self._sluit_blok()
        if self._art is not None:
            self._art.tekst = "\n\n".join(self._paras)
            self.artikelen.append(self._art)
        self._art, self._paras, self._body = None, [], False


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    html = data.decode("utf-8", errors="replace")
    p = _Wto()
    p.feed(html)
    p.close()
    p._eindig()
    if titel is None:
        koppen = [t for t in p.h1_teksten if t]
        titel = koppen[1] if len(koppen) > 1 else (koppen[0] if koppen else wet_id)
        titel = re.sub(r"\s+\)", ")", titel)
    return Geparseerd(wet_id=wet_id, titel=titel, versie=VERSIES.get(wet_id, STANDAARD_VERSIE),
                      bron_url=bron_url or URL.format(id=wet_id), artikelen=p.artikelen,
                      ruw=data, ruw_extensie="html", stijl="Art")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = URL.format(id=wet_id)
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
