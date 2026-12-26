"""MC: geconsolideerde codes van LégiMonaco (legimonaco.mc), één HTML-pagina per code (#62).

Het id is het stuk van het adres na `/code/` ("code-civil"), of het hele pad van een losse wet
("tnc/loi/2024/12-03-1.565") of van de grondwet ("constitution"). Elk artikel is een `section.art` met
`data-title="Article N"`; de tekst staat in `div.text`, de wijzigingsgeschiedenis in een `aside` (die valt weg). De
koppen erboven (`h2`…`h6`) vormen het pad; voetnoottekens (`*[1]`) vallen weg.
Ingetrokken artikelen ("Abrogé …") hebben geen `div.text` en tellen niet mee. De versie is de datum "Dernière modification". Geen robots.txt
(23-12-2026).
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://legimonaco.mc/{pad}/"

_VOETNOOT = re.compile(r"\*\[\d+\]")
_BLOK = {"p", "div", "li", "tr", "br", "table", "ul", "ol"}
_KOPPEN = {"h2", "h3", "h4", "h5", "h6"}
_LEEG = {"br", "img", "hr", "meta", "input", "link", "wbr", "source", "col"}


class _Lezer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.artikelen: list[Artikel] = []
        self.versie: str | None = None
        self._stapel: list[str] = []  # open elementen
        self._art: tuple[int, str] | None = None  # (diepte, nummer)
        self._tekst: int | None = None  # diepte van div.text
        self._delen: list[str] = []
        self._kop: tuple[int, str, list[str]] | None = None
        self._sla: int | None = None  # titel_tools (knoppen in de kop)
        self._pad: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        klassen = (a.get("class") or "").split()
        if tag in _BLOK and self._tekst is not None:
            self._delen.append("\n")
        if tag in _LEEG:
            return
        self._stapel.append(tag)
        diepte = len(self._stapel)
        if a.get("data-l10n-date") and self.versie is None:
            self.versie = a["data-l10n-date"]
        if tag == "section" and "art" in klassen:
            m = re.match(r"Article\s+(.+)", a.get("data-title") or "")
            if m:
                # "4 bis" → "4bis" en "410-21°" → "410-21", zoals de citeerregels het lezen
                self._art = (diepte, re.sub(r"(?<=\d) (?=bis\b|ter\b|quater\b)", "", _nummer(" ".join(m.group(1).split()).rstrip("°"))))
                self._delen = []
        elif tag == "div" and "text" in klassen and self._art and self._tekst is None:
            self._tekst = diepte
        elif tag in _KOPPEN and "section_ti" in klassen and not self._art:
            self._kop = (diepte, tag, [])
        elif "title_tools" in klassen:
            self._sla = diepte

    def handle_endtag(self, tag):
        if tag in _LEEG or tag not in self._stapel:
            return
        while self._stapel:
            diepte = len(self._stapel)
            dicht = self._stapel.pop()
            self._sluit(diepte)
            if dicht == tag:
                break

    def _sluit(self, diepte):
        if self._sla == diepte:
            self._sla = None
        if self._tekst == diepte:
            self._tekst = None
        if self._kop and self._kop[0] == diepte:
            _, niveau, stukken = self._kop
            for n in [n for n in self._pad if n >= niveau]:
                del self._pad[n]
            titel = _VOETNOOT.sub("", " ".join("".join(stukken).split()))
            if titel:
                self._pad[niveau] = titel
            self._kop = None
        if self._art and self._art[0] == diepte:
            alineas = [" ".join(r.split()) for r in "".join(self._delen).split("\n")]
            tekst = "\n\n".join(_VOETNOOT.sub("", r) for r in alineas if r)
            if tekst:
                pad = " › ".join(self._pad[n] for n in sorted(self._pad)) or None
                self.artikelen.append(Artikel(nummer=self._art[1], tekst=tekst, pad=pad))
            self._art = None

    def handle_data(self, data):
        if self._sla is not None:
            return
        if self._kop:
            self._kop[2].append(data)
        elif self._tekst is not None:
            # regeleinden in de broncode zijn geen alinea's
            self._delen.append(re.sub(r"\s+", " ", data))


def _nummer(nummer: str) -> str:
    """Eén schrijfwijze: "1er" is 1 (zoals in het Code civil) en "O.524-4" is "O. 524-4"."""
    return re.sub(r"^([LOA])\.(?=\d)", r"\1. ", re.sub(r"^1er$", "1", nummer))


def adres(wet_id: str) -> str:
    return BASIS.format(pad=wet_id if "/" in wet_id or wet_id == "constitution" else f"code/{wet_id}")


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    lezer = _Lezer()
    lezer.feed(data.decode("utf-8", "replace"))
    lezer.close()
    if not lezer.artikelen:
        raise ValueError(f"geen artikelen gevonden bij LégiMonaco voor {wet_id!r}")
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id, versie=lezer.versie or "geldende tekst",
        bron_url=adres(wet_id), artikelen=lezer.artikelen, ruw=data, ruw_extensie="html",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(adres(wet_id))
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel)
