"""US-FL: Florida Statutes op flsenate.gov (Online Sunshine, de officiële tekst van de Florida Legislature).

Id = hoofdstuknummer, bijvoorbeeld `605` (Florida Revised Limited Liability Company Act) of `671` (UCC, Chapter 671–680).
URL: `https://www.flsenate.gov/Laws/Statutes/<jaar>/Chapter<n>/All`; het laatste jaar waarvoor het hoofdstuk bestaat
wordt gebruikt (de Florida Statutes verschijnen jaarlijks). robots.txt (21-12-2026): `/Laws/` is toegestaan,
`Crawl-delay: 10` (staat in `http.HOST_TUSSENTIJD`); `/api/` is verboden en wordt niet gebruikt.

Opbouw: `<div class="Section">` met `SectionNumber` (“605.0101”), `Catchline`/`CatchlineText` (het opschrift),
`SectionBody` met `Subsection`, `Paragraph` en `SubParagraph` (elk met een `Number`), en `History` (valt weg). De
hoofdstukkop (`ChapterNumber`, `ChapterName`) en de titel (`TitleName`) vormen het `pad`. De oude site leg.state.fl.us
stuurt automatisch door naar dezelfde tekst.
"""
from __future__ import annotations

import re
from datetime import date
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.flsenate.gov/Laws/Statutes/{jaar}/Chapter{n}/All"
_NIVEAU = {"Subsection": 0, "Paragraph": 1, "SubParagraph": 2, "SubSubParagraph": 3}


def _schoon(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\xa0", " ").replace("\u2003", " ")).strip()


class _Hoofdstuk(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.artikelen: list[Artikel] = []
        self.titel = ""
        self.nummer = ""
        self.naam = ""
        self._stack: list[str | None] = []  # per open div: de klasse als die voor ons telt
        self._veld: str | None = None
        self._buf: list[str] = []
        self._art: dict | None = None
        self._niveau = 0
        self._regel: list[str] = []
        self._in_index = False
        self._weg = 0  # diepte binnen History
        self._body = False

    def _spoel(self) -> None:
        t = _schoon("".join(self._regel))
        if t and self._art is not None:
            self._art["regels"].append("    " * self._niveau + t)
        self._regel = []

    def _sluit(self) -> None:
        if self._art is not None:
            self._spoel()
            a = self._art
            pad = " › ".join(x for x in (self.titel, f"{self.nummer} {self.naam}".strip()) if x) or None
            self.artikelen.append(Artikel(nummer=a["nr"], tekst="\n\n".join(a["regels"]) or "(repealed)",
                                          opschrift=a["op"] or None, pad=pad))
        self._art = None
        self._body = False

    def handle_starttag(self, tag, attrs):
        klasse = (dict(attrs).get("class") or "").split()
        k = klasse[0] if klasse else ""
        if tag == "div":
            if self._weg:
                self._weg += 1
                self._stack.append(None)
                return
            self._stack.append(k)
            if k == "CatchlineIndex":
                self._in_index = True
            elif k == "Section":
                self._sluit()
                self._in_index = False
                self._art = {"nr": "", "op": "", "regels": []}
                self._niveau = 0
            elif k == "History" and self._art is not None:
                self._spoel()
                self._body = False
                self._weg = 1
            elif k in ("ChapterNumber", "ChapterName") and not self._in_index:
                self._veld, self._buf = k, []
            elif k in _NIVEAU and self._art is not None:
                self._spoel()
                self._niveau = _NIVEAU[k]
        elif tag == "span" and not self._weg:
            if k in ("TitleName", "ChapterName") and not self._in_index:
                self._veld, self._buf = k, []
            elif k == "SectionNumber" and self._art is not None and not self._art["nr"]:
                self._veld, self._buf = k, []
            elif k == "CatchlineText" and self._art is not None and not self._art["op"]:
                self._veld, self._buf = k, []
            elif k == "SectionBody" and self._art is not None:
                self._body = True

    def _in_body(self) -> bool:
        return self._body

    def handle_endtag(self, tag):
        if tag == "div" and self._stack:
            self._stack.pop()
            if self._weg:
                self._weg -= 1
            if self._veld in ("ChapterNumber", "ChapterName"):
                self._eind_veld()
        elif tag == "span" and self._veld:
            self._eind_veld()

    def _eind_veld(self) -> None:
        if self._veld:
            t = _schoon("".join(self._buf))
            if self._veld == "ChapterNumber":
                m = re.search(r"CHAPTER\s+(\S+)", t, re.I)
                self.nummer = f"Chapter {m.group(1)}" if m else t
            elif self._veld == "TitleName" and not self.titel:
                self.titel = t.title() if t.isupper() else t
            elif self._veld == "ChapterName":
                self.naam = t.title() if t.isupper() else t
            elif self._veld == "SectionNumber" and self._art is not None:
                self._art["nr"] = t.rstrip(".")
            elif self._veld == "CatchlineText" and self._art is not None:
                self._art["op"] = t.rstrip(".")
            self._veld = None

    def handle_data(self, data):
        if self._weg:
            return
        if self._veld:
            self._buf.append(data)
        elif self._art is not None and self._in_body():
            self._regel.append(data)

    def close(self) -> None:
        super().close()
        self._sluit()


def parse_hoofdstuk(html: str) -> _Hoofdstuk:
    p = _Hoofdstuk()
    p.feed(html)
    p.close()
    return p


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None, jaar: int | None = None) -> Geparseerd:
    p = parse_hoofdstuk(data.decode("utf-8", "replace"))
    naam = f"Florida Statutes {p.nummer or 'Chapter ' + wet_id}" + (f" · {p.naam}" if p.naam else "")
    return Geparseerd(wet_id=wet_id, titel=titel or naam, versie=str(jaar) if jaar else date.today().isoformat(),
                      bron_url=bron_url or BASIS.format(jaar=jaar or date.today().year, n=wet_id), artikelen=p.artikelen,
                      ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    nu = date.today().year
    with client(timeout=180.0) as c:
        for jaar in (nu, nu - 1, nu - 2):
            url = BASIS.format(jaar=jaar, n=wet_id)
            r = c.get(url)
            if r.status_code == 404:
                continue
            r.raise_for_status()
            g = parse(r.content, wet_id, url, titel, jaar)
            if g.artikelen:
                return g
    raise RuntimeError(f"Florida Statutes hoofdstuk {wet_id}: niet gevonden bij flsenate.gov ({nu - 2}–{nu})")
