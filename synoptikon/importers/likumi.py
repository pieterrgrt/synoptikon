"""LV: geconsolideerde wetgeving van likumi.lv (Latvijas Republikas tiesību akti).

likumi.lv is de officiële systematiseringssite van de uitgever Latvijas Vēstnesis. De voorwaarden
(`/par-mums/portala-lietosanas-noteikumi`, nagelezen 18-12-2026) zeggen dat de toegang vrij en gratis is, dat
gebruikers geen handelingen mogen doen tegen de veiligheid, stabiliteit en snelheid van de portal, en dat de
gesystematiseerde teksten informatief zijn (de officiële publicatie prevaleert). robots.txt staat de
documentpagina's `/ta/id/...` toe, met `Crawl-delay: 1` (18-12-2026).

De pagina's zijn HTML. Koppen staan in `div.TV212` (daļa › sadaļa › nodaļa › apakšnodaļa en diepere
tussenkoppen); artikelen in `div.TV213[data-pfx=p][data-num]`, met de nummers als `1401` of `2_1` (wij maken
daar `2.1` van). De tekst van een artikel staat in de `p.TV213`-elementen; `p.labojumu_pamats` (wijzigingsnotities)
en de `info-icon-wrapper` (filmfragmenten, notities, rechtspraak) vallen weg. In de kodeksen begint het eerste
artikel met `<B>1.</B>`; in de gewone wetten met `<B>1.pants. Opschrift</B>` (opschrift) en volgt de tekst in
daaropvolgende alinea's. De versie is de nieuwste `redakcijas-datums`-datum in de pagina die niet voorbij is.
"""
from __future__ import annotations

import re
from datetime import date
from html import unescape
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

WEB = "https://likumi.lv/ta/id/{id}"
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
_SKIP_CLASS = {"info-icon-wrapper", "panta-doc-npk", "panta-piezimite", "court"}
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_PANTS = re.compile(r"^\s*\d+(?:[._]\d+|\.?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)?\.?\s*pants\.?\s*(.*)$", re.S)
_NUMMER = re.compile(r"^\s*\d+(?:(?:\.\d+)|[⁰¹²³⁴⁵⁶⁷⁸⁹]+)?\.\s*")
_KOP_NOTITIE = re.compile(
    r"\s+\((?:Nodaļas|Sadaļas|Apakšnodaļas|Iedaļas|Sadaļa|Nodaļa|Ar grozījumiem|Papildināta|Svītrota)[^)]*\)?.*$",
    re.I,
)


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def _schoon_kop(t: str) -> str:
    return _norm(_KOP_NOTITIE.sub("", _norm(t)))


def _niveau(kop: str) -> int:
    k = kop.lower()
    if "apakšnodaļa" in k:
        return 3
    if "nodaļa" in k:
        return 2
    if "sadaļa" in k:
        return 1
    if "daļa" in k:
        return 0
    return 4


class _Lezer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, set[str], dict[str, str]]] = []
        self.in_body = False
        self.body_depth = 0
        self.skip_depth = 0
        self.heading: dict | None = None
        self.article: dict | None = None
        self.paragraph: dict | None = None
        self.headings: dict[int, str] = {}
        self.artikelen: list[dict] = []
        self.sup = 0

    def handle_starttag(self, tag, attrs):
        self._start(tag, attrs, self_closing=False)

    def handle_startendtag(self, tag, attrs):
        self._start(tag, attrs, self_closing=True)

    def _start(self, tag, attrs, *, self_closing):
        a = {k: v or "" for k, v in attrs}
        klassen = set(a.get("class", "").split())
        if tag not in _VOID and not self_closing:
            self.stack.append((tag, klassen, a))
        d = len(self.stack)
        if tag == "div" and "doc-body" in klassen and not self.in_body:
            self.in_body, self.body_depth = True, d
        if not self.in_body:
            return
        if not self.skip_depth and tag in ("div", "span", "p", "a") and (klassen & _SKIP_CLASS or klassen & {"labojumu_pamats"}):
            self.skip_depth = d
        if self.skip_depth:
            return
        if tag == "sup":
            self.sup += 1
        if tag == "br" and (self.paragraph or self.heading):
            if self.paragraph:
                self.paragraph["delen"].append(" ")
            elif self.heading:
                self.heading["delen"].append(" ")
            return
        if tag == "div" and "TV212" in klassen and self.heading is None and self.article is None:
            self.heading = {"depth": d, "delen": []}
        elif tag == "div" and "TV213" in klassen and a.get("data-pfx") == "p" and a.get("data-num") and self.article is None:
            self.article = {"depth": d, "num": a["data-num"], "paras": []}
        elif tag == "p" and self.article is not None and self.paragraph is None and "labojumu_pamats" not in klassen:
            if self.heading is None:
                self.paragraph = {"depth": d, "delen": []}
        elif tag == "div" and "TV212" in klassen and self.article is not None and self.heading is None:
            # Een kop binnen een artikelcontainer (zeldzaam); als gewone tussenkop behandelen.
            pass

    def handle_endtag(self, tag):
        d = len(self.stack)
        if self.skip_depth and d == self.skip_depth:
            self.skip_depth = 0
        if tag == "sup" and self.sup:
            self.sup -= 1
        if self.in_body:
            if tag == "p" and self.paragraph is not None and self.paragraph["depth"] == d:
                tekst = _norm("".join(self.paragraph["delen"]))
                if tekst:
                    self.article["paras"].append(tekst)
                self.paragraph = None
            if tag == "div" and self.heading is not None and self.heading["depth"] == d:
                kop = _schoon_kop("".join(self.heading["delen"]))
                if kop:
                    niveau = _niveau(kop)
                    for k in [k for k in self.headings if k >= niveau]:
                        del self.headings[k]
                    self.headings[niveau] = kop
                self.heading = None
            if tag == "div" and self.article is not None and self.article["depth"] == d:
                self._sluit_artikel()
        if self.stack:
            if self.stack[-1][0] == tag:
                self.stack.pop()
            else:
                for i in range(len(self.stack) - 1, -1, -1):
                    if self.stack[i][0] == tag:
                        del self.stack[i:]
                        break
        if self.in_body and tag == "div" and d == self.body_depth:
            self.in_body = False

    def handle_data(self, data):
        if not self.in_body or self.skip_depth:
            return
        if self.sup:
            data = data.translate(_SUP)
        if self.paragraph is not None:
            self.paragraph["delen"].append(data)
        elif self.heading is not None:
            self.heading["delen"].append(data)

    def _sluit_artikel(self):
        a = self.article
        self.article = None
        paras = a["paras"]
        opschrift: str | None = None
        if paras and (m := _PANTS.match(paras[0])):
            opschrift = m.group(1).strip().rstrip(".") or None
            paras = paras[1:]
        elif paras:
            paras = [_NUMMER.sub("", paras[0], count=1).strip()] + paras[1:]
        nummer = a["num"].replace("_", ".")
        pad = " › ".join(self.headings[k] for k in sorted(self.headings)) or None
        self.artikelen.append({"nummer": nummer, "opschrift": opschrift, "tekst": "\n\n".join(p for p in paras if p), "pad": pad})


def _versie(html: str, datum: str | date | None = None) -> str:
    peil = datum.isoformat() if isinstance(datum, date) else str(datum or date.today())
    data = [f"{j}-{m}-{d}" for j, m, d in re.findall(r"redakcijas-datums/(\d{4})/(\d{2})/(\d{2})", html)]
    geldig = [d for d in data if d <= peil]
    return max(geldig) if geldig else peil


def _titel(html: str) -> str | None:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if not m:
        return None
    return _norm(unescape(re.sub(r"<[^>]+>", "", m.group(1)))) or None


def parse(data: bytes | str, wet_id: str, *, titel: str | None = None, datum: str | date | None = None,
          bron_url: str | None = None) -> Geparseerd:
    ruw = data if isinstance(data, bytes) else data.encode("utf-8")
    html = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    lezer = _Lezer()
    lezer.feed(html)
    lezer.close()
    artikelen = [Artikel(nummer=a["nummer"], tekst=a["tekst"], opschrift=a["opschrift"], pad=a["pad"])
                 for a in lezer.artikelen]
    return Geparseerd(wet_id=wet_id, titel=titel or _titel(html) or wet_id, versie=_versie(html, datum),
                      bron_url=bron_url or WEB.format(id=wet_id), artikelen=artikelen, ruw=ruw,
                      ruw_extensie="html", stijl="Art")


def _haal(url: str) -> bytes:
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None, datum: str | date | None = None) -> Geparseerd:
    url = WEB.format(id=wet_id)
    return parse(_haal(url), wet_id, titel=titel, datum=datum, bron_url=url)
