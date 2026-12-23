"""PS: Maqam (maqam.najah.edu, An-Najah-universiteit), een universitaire en dus tweede bron, in het Arabisch.

`/legislation/<id>/` is een hele wet: koppen in `<h5>` (boek of hoofdstuk) en `<h6>` (afdeling), per artikel een `<dt>`
met `المادة (N)` en de tekst in de `<dd>` erna. Boven een gewijzigd artikel zet Maqam een melding
(`div.alert`) met het wijzigingsbesluit. Die hoort niet bij de wettekst: het artikel krijgt als opschrift "ملغاة"
(vervallen; bij een geschrapt deel ook de volgende artikelen van dat boek), "مفسرة" (uitgelegd door het
constitutionele hof) of "معدلة" (gewijzigd). Of de getoonde tekst die van vóór of na de wijziging is, is niet vastgesteld. De gebruiksvoorwaarden (/pages/terms-of-use/) staan inzien en verkrijgen van de gegevens toe en
verbieden overnemen niet; robots.txt bestaat niet (404) (23-12-2026).
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://maqam.najah.edu/legislation/"
# id van de wet → datum (1 januari van het jaar van uitvaardiging)
NORMEN = {"11": "2003-01-01", "16": "1966-01-01", "1211": "2021-01-01", "4": "2001-01-01", "8": "2001-01-01",
          "20": "2001-01-01", "1": "2000-01-01", "84": "2005-01-01"}
_NUMMER = re.compile(r"(?:ال)?مادة\s*\(?\s*(\d+)\s*\)?\s*(مكرر)?")
# alleen een heel artikel of deel: het schrappen van woorden of een lid begint met "عدلت"
_VERVALLEN = re.compile(r"^(?:[أا]لغيت(?: هذه المادة)? ?بموجب|تم [اإ]لغاء (هذه المادة|الباب|الفصل))")


def _label(melding: str) -> str:
    if _VERVALLEN.match(melding):
        return "ملغاة"
    return "مفسرة" if "حكمت المحكمة" in melding and "بتفسير" in melding else "معدلة"


class _Lezer(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.stukken: list[tuple[str, str]] = []  # (soort, tekst)
        self.soort: str | None = None
        self.buf: list[str] = []
        self.melding = 0  # nesting van <div> binnen een wijzigingsmelding

    def _sluit(self) -> None:
        if self.soort:
            regels = (" ".join(r.replace("\xa0", " ").split()) for r in "".join(self.buf).split("\x00"))
            tekst = "\n".join(filter(None, regels))
            if tekst:
                self.stukken.append((self.soort, tekst))
        self.soort, self.buf = None, []

    def handle_starttag(self, tag, attrs):
        if tag == "div" and (self.melding or "alert" in (dict(attrs).get("class") or "").split()):
            if not self.melding:
                self._sluit()
                self.stukken.append(("melding", ""))
                self.soort_na = "dd"
            self.melding += 1
        elif self.melding:
            return
        elif tag in ("h5", "h6", "dt", "dd"):
            self._sluit()
            self.soort = tag
        elif tag in ("br", "p", "li", "tr"):
            self.buf.append("\x00")

    def handle_endtag(self, tag):
        if self.melding:
            self.melding -= tag == "div"
            if not self.melding:
                self.soort = self.soort_na
        elif tag == self.soort:
            self._sluit()
        elif tag in ("p", "li", "tr"):
            self.buf.append("\x00")

    def handle_data(self, data):
        if self.melding:
            soort, tekst = self.stukken[-1]
            self.stukken[-1] = (soort, " ".join(f"{tekst} {data}".split()))
        elif self.soort:
            self.buf.append(data.replace("\n", " "))


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    lezer = _Lezer()
    lezer.feed(data.decode("utf-8", "replace"))
    lezer._sluit()
    artikelen: dict[str, Artikel] = {}
    niveaus: dict[str, str] = {}
    nummer: str | None = None
    label: str | None = None
    geschrapt: str | None = None  # kop van een boek dat in zijn geheel vervallen is
    for soort, tekst in lezer.stukken:
        if soort in ("h5", "h6"):
            if soort == "h5":
                niveaus.pop("h6", None)
            niveaus[soort] = tekst.replace("\n", " ")
        elif soort == "melding":
            label = "ملغاة" if label == "ملغاة" else _label(tekst)
            if (m := _VERVALLEN.match(tekst)) and m.group(1) == "الباب":
                geschrapt = niveaus.get("h5")
        elif soort == "dt":
            label = None
            m = _NUMMER.search(tekst)
            nummer = (m.group(1) + (" مكرر" if m.group(2) else "")) if m else None
        elif nummer:
            pad = " › ".join(niveaus[n] for n in ("h5", "h6") if n in niveaus) or None
            artikelen.setdefault(nummer, Artikel(nummer=nummer, tekst=tekst.replace("\n", "\n\n"), pad=pad,
                                                  opschrift="ملغاة" if geschrapt and niveaus.get("h5") == geschrapt else label))
            nummer = None
    if not artikelen:
        raise ValueError(f"maqam: geen artikelen in {wet_id}")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=NORMEN.get(wet_id, "1900-01-01"),
                      bron_url=f"{BASIS}{wet_id}/", artikelen=list(artikelen.values()), ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(f"{BASIS}{wet_id}/")
        r.raise_for_status()
    return parse(r.content, wet_id, titel)
