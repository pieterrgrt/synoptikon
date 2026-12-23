"""BO: LexiVox (lexivox.org, Devenet SRL), een private uitgever en dus een tweede bron.

`/norms/<id>.html` is een hele norm: koppen `<h2>`–`<h6>`, artikelen als `<p><strong>Artículo 3°.- (Opschrift)
</strong>` met de tekst erachter of in een lijst eronder. LexiVox houdt de oorspronkelijke tekst aan: latere
wijzigingen zijn niet verwerkt. De overgangs- en slotwetten die opnieuw bij artikel 1 beginnen, vallen weg.
robots.txt bestaat niet (404, 23-12-2026).
"""
from __future__ import annotations

from html.parser import HTMLParser
import re

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.lexivox.org/norms/"
# id → datum van de norm (de tekst is zo oud als de afkondiging)
NORMEN = {"BO-CPE-20090207": "2009-02-07", "BO-COD-DL12760B": "1975-08-06", "BO-COD-DL14379": "1977-02-25",
          "BO-L-N439": "2013-11-19", "BO-L-N453": "2013-12-06"}
_ARTIKEL = re.compile(r"^Art[íi]culo\s+(\d+)\s*[°º]?\s*(bis|ter)?\s*\.?\s*-?\s*", re.I)
_ROMEINS = ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))


def _romeins(n: int) -> str:
    uit = ""
    for waarde, teken in _ROMEINS:
        while n >= waarde:
            uit, n = uit + teken, n - waarde
    return uit


class _Lezer(HTMLParser):
    """Zet de pagina om in blokken (soort, tekst): `h` kop, `p` alinea, `li` onderdeel van een lijst."""

    def __init__(self) -> None:
        super().__init__()
        self.blokken: list[tuple[str, int, str]] = []
        self.buf: list[str] = []
        self.soort = None
        self.niveau = 0
        self.lijsten: list[list] = []  # [soort nummering, teller]
        self.over = 0

    def _sluit(self) -> None:
        tekst = " ".join("".join(self.buf).replace("\xa0", " ").split())
        if tekst and self.soort:
            self.blokken.append((self.soort, self.niveau, tekst))
        self.buf = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self.over += 1
        elif re.fullmatch(r"h[1-6]", tag):
            self._sluit()
            self.soort, self.niveau = "h", int(tag[1])
        elif tag in ("p", "td", "div"):
            self._sluit()
            self.soort = "p"
        elif tag in ("ol", "ul"):
            self._sluit()
            self.lijsten.append([(a.get("type") or "1") if tag == "ol" else None, 0])
        elif tag == "li":
            self._sluit()
            self.soort = "li"
            if self.lijsten:
                soort, teller = self.lijsten[-1]
                self.lijsten[-1][1] = teller = teller + 1
                merken = {"I": _romeins(teller), "a": chr(96 + teller), "A": chr(64 + teller), "1": str(teller)}
                self.buf.append(f"{merken[soort]}. " if soort in merken else "- ")
        elif tag == "br":
            self.buf.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.over -= 1
        elif tag in ("ol", "ul"):
            self._sluit()
            if self.lijsten:
                self.lijsten.pop()
        elif re.fullmatch(r"h[1-6]|p|li|td|div", tag):
            self._sluit()
            self.soort = None

    def handle_data(self, data):
        if not self.over:
            if self.soort is None and data.strip():
                self.soort = "p"
            self.buf.append(data)


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    lezer = _Lezer()
    lezer.feed(data.decode("utf-8", "replace"))
    lezer._sluit()
    artikelen: list[Artikel] = []
    niveaus: dict[int, str] = {}
    huidig: tuple[str, str | None, str | None] | None = None
    alineas: list[str] = []
    vorige = 0

    def sluit() -> None:
        nonlocal huidig, alineas
        if huidig and alineas:
            artikelen.append(Artikel(nummer=huidig[0], tekst="\n\n".join(alineas), opschrift=huidig[1], pad=huidig[2]))
        huidig, alineas = None, []

    for soort, niveau, tekst in lezer.blokken:
        if tekst in ("Nota importante", "Enlaces con otros documentos") and artikelen:
            break
        if soort == "h":
            sluit()
            for lager in [n for n in niveaus if n >= niveau]:
                del niveaus[lager]
            niveaus[niveau] = tekst
        elif soort == "p" and (m := _ARTIKEL.match(tekst)):
            n = int(m.group(1))
            if artikelen and n == 1:
                break  # de bijbehorende slot- en invoeringswetten beginnen opnieuw
            sluit()
            if n < vorige:
                continue
            nr = m.group(1)
            if vorige and n > vorige + 100:  # tikfout in de bron (Código de Comercio: 1879 voor 1679)
                n, nr = vorige + 1, str(vorige + 1)
            vorige = n
            rest = tekst[m.end():]
            opschrift = None
            if k := re.match(r"\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*\.?\s*", rest):
                opschrift, rest = k.group(1), rest[k.end():]
            pad = " › ".join(niveaus[i] for i in sorted(niveaus) if i > 1) or None
            huidig = (nr + (f" {m.group(2).lower()}" if m.group(2) else ""), opschrift, pad)
            if rest.strip(" ."):
                alineas.append(rest)
        elif huidig:
            alineas.append(tekst)
    sluit()
    if not artikelen:
        raise ValueError(f"lexivox: geen artikelen in {wet_id}")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=NORMEN.get(wet_id, "1900-01-01"),
                      bron_url=f"{BASIS}{wet_id}.html", artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(f"{BASIS}{wet_id}.html")
        r.raise_for_status()
    return parse(r.content, wet_id, titel)
