"""MO: wetboeken van Macau uit het Boletim Oficial (bo.dsaj.gov.mo), Portugese tekst op één HTML-pagina (#62).

Het id is het pad zonder `.asp` ("99/31/codcivpt/codciv0001"). De pagina is de bijgehouden tekst: koppen in `h2`/`h3`
(Livro, Título, Capítulo …, dan "Artigo N.º" met het opschrift in de volgende `h3`) en de leden als `p`. Rode noten
("* Alterado - Consulte também: Lei n.º …") en de sterretjes zijn van de redactie en vallen weg; de jongste wet uit
die noten is de versie. Ingetrokken artikelen ("Artigo 1327.º a Artigo 1329.º") hebben geen tekst en tellen niet mee.
robots.txt van bo.dsaj.gov.mo laat alles toe (23-12-2026); de pagina is in windows-1252.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://bo.dsaj.gov.mo/bo/i/{id}.asp"

_ARTIKEL = re.compile(r"^Artigo\s+(\d+)\.?º(-[A-Z]+)?$")
_NIVEAUS = ("LIVRO", "TÍTULO", "SUBTÍTULO", "CAPÍTULO", "SECÇÃO", "SUBSECÇÃO", "DIVISÃO", "SUBDIVISÃO")
_NIVEAU = re.compile(rf"^({'|'.join(_NIVEAUS)})\s+[\dIVXLÚNICO]+(-[A-Z])?$")
_NOOT = re.compile(r"^\*|^Alteração de expressão")
_WET = re.compile(r"Lei n\.º\s*(\d+)/(\d{4})")


class _Lezer(HTMLParser):
    """Alle `h2`, `h3` en `p` als (tag, tekst)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blokken: list[tuple[str, str]] = []
        self._tag: str | None = None
        self._delen: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3", "p"):
            self._klaar()
            self._tag = tag
        elif tag == "br":
            self._delen.append(" ")
        elif tag in ("hr", "table"):
            self._klaar()

    def handle_endtag(self, tag):
        if tag == self._tag:
            self._klaar()

    def handle_data(self, data):
        if self._tag:
            self._delen.append(data)

    def _klaar(self):
        tekst = " ".join("".join(self._delen).split())
        if self._tag and tekst:
            self.blokken.append((self._tag, tekst))
        self._tag, self._delen = None, []


def artikelen(blokken: list[tuple[str, str]]) -> list[Artikel]:
    uit: list[tuple[Artikel, list[str]]] = []
    pad: dict[int, str] = {}
    open_niveau: int | None = None
    lopend = False  # binnen een artikel
    wacht_opschrift = False
    for tag, tekst in blokken:
        if _NOOT.match(tekst):
            continue
        kaal = tekst.rstrip("* ")
        if tag != "p":
            m = _ARTIKEL.match(kaal)
            if m:
                nummer = m.group(1) + (m.group(2) or "")
                uit.append((Artikel(nummer=nummer, tekst="", pad=" › ".join(pad[r] for r in sorted(pad)) or None), []))
                lopend, wacht_opschrift, open_niveau = True, True, None
                continue
            niveau = _NIVEAU.match(kaal)
            if niveau:
                rang = _NIVEAUS.index(niveau.group(1))
                for r in [r for r in pad if r >= rang]:
                    del pad[r]
                pad[rang] = kaal
                open_niveau, lopend = rang, False
            elif open_niveau is not None:
                pad[open_niveau] += " — " + kaal
                open_niveau = None
            elif wacht_opschrift and kaal.startswith("("):
                uit[-1][0].opschrift = kaal.strip("() ")
                wacht_opschrift = False
            else:
                lopend = False  # een andere kop sluit het artikel
        elif lopend:
            uit[-1][1].append(re.sub(r"(?<=[.;:,»\)])\s*\*+$", "", tekst))
            wacht_opschrift = False
    for artikel, delen in uit:
        artikel.tekst = "\n\n".join(delen)
    return [a for a, _ in uit if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    lezer = _Lezer()
    lezer.feed(data.decode("cp1252", "replace"))
    lezer.close()
    gevonden = artikelen(lezer.blokken)
    if not gevonden:
        raise ValueError(f"geen artikelen gevonden in het Boletim Oficial voor {wet_id!r}")
    wetten = [(int(j), int(n)) for t, tekst in lezer.blokken if _NOOT.match(tekst) for n, j in _WET.findall(tekst)]
    jaar, nummer = max(wetten, default=(0, 0))
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id,
        versie=f"gewijzigd t/m Lei n.º {nummer}/{jaar}" if wetten else "geldende tekst",
        bron_url=BASIS.format(id=wet_id), artikelen=gevonden, ruw=data, ruw_extensie="html",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(BASIS.format(id=wet_id))
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel)
