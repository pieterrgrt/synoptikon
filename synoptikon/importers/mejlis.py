"""TM: codes van Turkmenistan als HTML op de site van de Mejlis (mejlis.gov.tm, Russisch) (#317).

``/single-code/<id>?lang=ru`` zet de hele code in ``<div class="text_content">``, een alinea per regel. Voor de
code staat de invoeringswet, met een eigen "Статья 1": de reeks met de meeste tekst is de code.
robots.txt: alles toegestaan (23-12-2026).
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://mejlis.gov.tm/single-code"
_KOP = re.compile(r"^Статья\s+(\d{1,4}(?:[-¹²³]\d{0,2}|\.\d{1,2})?)(?:\.\s*|\s+|$)(.*)$")
_NIVEAUS = (("ЧАСТЬ", 0), ("РАЗДЕЛ", 1), ("ПОДРАЗДЕЛ", 2), ("ГЛАВА", 3), ("ПАРАГРАФ", 4), ("§", 4))
_NIVEAU = re.compile(r"^(ЧАСТЬ|РАЗДЕЛ|ПОДРАЗДЕЛ|ГЛАВА|ПАРАГРАФ|§)\s*([IVXLCІХ\d]+|[А-ЯЁ]+АЯ|[А-ЯЁ]+ИЙ|[А-ЯЁ]+ОЙ)?\.?\s*(.*)$", re.I)


class _Regels(HTMLParser):
    """Eén regel per alinea van de tekstkolom."""

    def __init__(self) -> None:
        super().__init__()
        self.regels: list[str] = []
        self._diep = 0  # > 0 binnen div.text_content
        self._stuk: list[str] = []
        self._sup = False  # "Статья 91<sup>1</sup>" is artikel 91-1, niet 911

    def _klaar(self) -> None:
        regel = " ".join("".join(self._stuk).split())
        if regel:
            self.regels.append(regel)
        self._stuk = []

    def handle_starttag(self, tag, attrs):
        self._sup = self._sup or tag == "sup"
        if tag == "div" and (self._diep or "text_content" in (dict(attrs).get("class") or "").split()):
            self._diep += 1
        if self._diep and tag in ("p", "br", "tr", "li", "h1", "h2", "h3", "h4"):
            self._klaar()

    def handle_endtag(self, tag):
        if tag == "sup":
            self._sup = False
        if self._diep and tag in ("p", "tr", "li", "h1", "h2", "h3", "h4", "div"):
            self._klaar()
        if tag == "div" and self._diep:
            self._diep -= 1

    def handle_data(self, data):
        if self._diep:
            if self._sup and data.strip().isdigit() and self._stuk and self._stuk[-1].rstrip()[-1:].isdigit():
                data = "-" + data.strip()
            self._stuk.append(data)


def artikelen(regels: list[str]) -> list[Artikel]:
    reeksen: list[list[tuple[Artikel, list[str]]]] = [[]]
    niveaus: dict[int, str] = {}
    lopend: list[str] | None = None
    vers: dict[int, str] = {}  # niveaus sinds het laatste artikel
    open_niveau: int | None = None  # niveaukop zonder titel: de volgende regel is de titel
    for regel in regels:
        kop = _KOP.match(regel)
        if kop:
            nummer = kop.group(1).rstrip(".")
            # De bron verliest soms het superschrift: "911" na "91" is artikel 91-1.
            vorige = reeksen[-1][-1][0].nummer.split("-")[0] if reeksen[-1] else ""
            if vorige and len(nummer) == len(vorige) + 1 and nummer.startswith(vorige) and int(nummer) != int(vorige) + 1:
                nummer = f"{vorige}-{nummer[-1]}"
            if nummer == "1" and reeksen[-1]:
                reeksen.append([])
                # de kopjes vlak vóór artikel 1 horen bij de nieuwe reeks, wat daarvoor stond niet
                niveaus = dict(vers)
            vers = {}
            lopend = []
            pad = " › ".join(niveaus[r] for r in sorted(niveaus)) or None
            reeksen[-1].append((Artikel(nummer=nummer, opschrift=kop.group(2).strip(" .") or None, tekst="", pad=pad), lopend))
            open_niveau = None
            continue
        niveau = _NIVEAU.match(regel)
        # "ГЛАВА 1 …" of "Глава 1. …"; een zin in de tekst eindigt op een punt of is lang
        if niveau and (regel.split()[0].isupper() or regel.startswith(("§", "раздел ", "глава "))
                       or (niveau.group(2) and regel[0].isupper() and len(regel) < 150 and regel[-1] not in ".;:,")):
            rang = dict(_NIVEAUS)[niveau.group(1).upper()]
            for r in [r for r in niveaus if r >= rang]:
                del niveaus[r]
            niveaus[rang] = vers[rang] = regel.rstrip(" .")
            # zonder titel, of de titel loopt door ("… ИЗМЕНЕНИЕ И"): de volgende regel in hoofdletters hoort erbij
            open_niveau = None if niveau.group(3) and not regel.endswith((" И", ",", " В", " О", " ОБ", " ПО", " НА", " С")) else rang
            lopend = None
        elif open_niveau is not None and regel == regel.upper():
            niveaus[open_niveau] += " " + regel
            vers[open_niveau] = niveaus[open_niveau]
        elif regel.startswith("Приложение №"):
            lopend = open_niveau = None  # bijlagen horen niet bij het laatste artikel
        elif lopend is not None:
            artikel = reeksen[-1][-1][0]
            if not lopend and artikel.opschrift and regel[0].islower():  # opschrift over twee alinea's
                artikel.opschrift += " " + regel
            else:
                lopend.append(regel)
    beste = max(reeksen, key=lambda reeks: sum(len(r) for _, t in reeks for r in t))
    for artikel, tekst in beste:
        artikel.tekst = "\n\n".join(tekst) or artikel.opschrift or ""
    return [a for a, _ in beste if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    p = _Regels()
    p.feed(data.decode("utf-8", errors="replace"))
    p.close()
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id, versie="geldende tekst (Mejlis)", bron_url=f"{BASIS}/{wet_id}?lang=ru",
        artikelen=artikelen(p.regels), ruw=data, ruw_extensie="html",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(f"{BASIS}/{wet_id}?lang=ru")
        r.raise_for_status()
        return parse(r.content, wet_id, titel=titel)
