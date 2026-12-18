"""HR: Narodne novine, ELI-HTML van de geconsolideerde wetten.

De Kroatische staatsbladuitgever Narodne novine publiceert elk besluit onder
een ELI-adres: `https://narodne-novine.nn.hr/eli/sluzbeni/{jaar}/{nummer}/{akt}`.
De pagina bevat de volledige tekst in HTML en de metadata (datum, ELI);
`/json-ld` en `/rdf` geven dezelfde metadata machineleesbaar. Voor
geconsolideerde teksten gebruiken we de apart gepubliceerde "pročišćeni
tekst"-uitgaven als die er zijn (Ustav, ZPP, ZTD), anders de bekendmaking zelf
(ZOO, ZZP, ZMPP).

De HTML komt uit Word: elke alinea is een `<p>` met een klasse. Artikelen
beginnen met "Članak N." (ook "Članak 34.a" en "Članak 38. brisan"); hun
opschrift staat er in de meeste wetten direct vóór, in een cursieve of
gecentreerde kop. Structurele koppen staan er ook vóór: `Dio`/`DIO` (niveau 1),
`Glava`/`GLAVA`/`POGLAVLJE` (2) en `Odsjek`/`Odjeljak`/`ODJELJAK` (3); in de
nieuwe opmaak staat het niveau in de klasse (`T-12-9-sred`, `T-11-9-sred`,
`T-10-9-sred`), in de oudere in `nas-129…`, `nas-119…`, `nas-109…`. Redactionele
noten (`clanak-kurziv`, `t-8-7-sa-uvlakom`) vallen weg.

Datum: de datum van het gedrukte nummer (`NN 101/2017 (12.10.2017.)`) als
`jjjj-mm-dd`; die verandert alleen als de uitgave opnieuw wordt geplaatst.
"""
from __future__ import annotations

import re
from html import unescape
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

URL = "https://narodne-novine.nn.hr/eli/sluzbeni/{id}"

_ART = re.compile(r"^Članak\s+(\d+[a-z]?(?:\.[a-z])?)\.?(?:\s+(brisan))?$", re.I)
_DATUM = re.compile(r"NN\s+\d+/\d{4}\s*\((\d{1,2})\.(\d{1,2})\.(\d{4})\.\)")
_DATUM_TABEL = re.compile(r"Datum tiskanog izdanja:\s*</span>\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\.", re.I)
_TITEL = re.compile(r'<div id="sticky"[^>]*>.*?<h2>(.*?)</h2>', re.S | re.I)


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def _kop(t: str, scheider: str = " ") -> str:
    """Kop met regeleinden (`DIO PRVI<br>OPĆE ODREDBE`) op één regel."""
    regels = [_norm(r) for r in t.splitlines() if _norm(r)]
    return scheider.join(regels)


class _Html(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.paragrafen: list[tuple[str, str]] = []
        self._klasse: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self._klasse = dict(attrs).get("class", "")
            self._buf = []
        elif tag == "br" and self._klasse is not None:
            self._buf.append("\n")

    def handle_startendtag(self, tag, attrs):
        if tag == "br" and self._klasse is not None:
            self._buf.append("\n")

    def handle_endtag(self, tag):
        if tag == "p" and self._klasse is not None:
            self.paragrafen.append((self._klasse, "".join(self._buf)))
            self._klasse = None
            self._buf = []

    def handle_data(self, data):
        if self._klasse is not None:
            self._buf.append(data)


def _klassen(klasse: str) -> set[str]:
    return {k.lower() for k in klasse.split()}


def _is_marker(klasse: str, tekst: str) -> re.Match | None:
    k = _klassen(klasse)
    if not any(x == "clanak" or x.startswith("clanak-") for x in k):
        return None
    if any("kurziv" in x for x in k):
        return None
    return _ART.match(tekst)


def _structuur(klasse: str, raw: str) -> tuple[int, str, bool] | None:
    """(niveau, kop, is_vervolg) voor een structurele kop, anders None."""
    k = _klassen(klasse)
    if any(x.startswith("nas-129") for x in k):
        return 1, _kop(raw), any(x.endswith("fett") for x in k)
    if any(x.startswith("nas-119") for x in k):
        return 2, _kop(raw), any(x.endswith("fett") for x in k)
    if any(x.startswith("nas-109") for x in k):
        return 3, _kop(raw), any(x.endswith("fett") for x in k)
    for token, niveau in (("t-12-9-sred", 1), ("t-11-9-sred", 2), ("t-10-9-sred", 3), ("t-10-9-fett", 4)):
        if token in k:
            return niveau, _kop(raw, " · "), False
    return None


def _is_titel(klasse: str, tekst: str) -> bool:
    k = _klassen(klasse)
    if any("kurz-s" in x for x in k) or "nas-98fett" in k or "t-9-8-sredina" in k:
        return True
    if any(x == "t-10-9-kurz" for x in k):
        return True
    if any(x == "x-1-u-zagradi" for x in k) and not tekst.startswith("("):
        return True
    if any(x == "clanak" for x in k) and not _ART.match(tekst):
        return True
    return False


def _is_noot(klasse: str) -> bool:
    k = _klassen(klasse)
    return any("clanak-kurziv" in x for x in k) or any("t-8-7-sa-uvlakom" in x for x in k) or any("kurziv" in x for x in k)


def _versie(h: str) -> str:
    m = _DATUM.search(h) or _DATUM_TABEL.search(h)
    if m:
        dag, maand, jaar = m.groups()
        return f"{jaar}-{int(maand):02d}-{int(dag):02d}"
    return ""


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    h = data.decode("utf-8", "replace") if isinstance(data, bytes) else str(data)
    ruw = data if isinstance(data, bytes) else h.encode("utf-8")
    p = _Html()
    p.feed(h)
    p.close()

    if titel is None:
        m = _TITEL.search(h)
        titel = _norm(unescape(re.sub(r"<[^>]+>", "", m.group(1)))) if m else wet_id

    artikelen: list[Artikel] = []
    stapel: list[tuple[int, str]] = []
    nummer: str | None = None
    opschrift: str | None = None
    tekstregels: list[str] = []
    brisan = False
    art_pad: str | None = None

    def beëindig() -> None:
        nonlocal nummer, opschrift, tekstregels, brisan, art_pad
        if nummer is not None:
            tekst = "\n\n".join(tekstregels)
            if brisan and not tekst:
                tekst = "(brisan)"
            artikelen.append(Artikel(nummer=nummer, tekst=tekst, opschrift=opschrift, pad=art_pad))
        nummer, opschrift, tekstregels, brisan, art_pad = None, None, [], False, None

    wachtend_opschrift: str | None = None
    for klasse, ruw_tekst in p.paragrafen:
        tekst = _norm(ruw_tekst)
        if not tekst:
            continue
        m = _is_marker(klasse, tekst)
        if m:
            beëindig()
            nummer = m.group(1).lower()
            brisan = bool(m.group(2))
            opschrift, wachtend_opschrift = wachtend_opschrift, None
            art_pad = " › ".join(t for _, t in stapel) or None
            continue
        if _is_noot(klasse):
            continue
        st = _structuur(klasse, ruw_tekst)
        if st:
            niveau, kop, vervolg = st
            if vervolg and stapel and stapel[-1][0] == niveau:
                stapel[-1] = (niveau, f"{stapel[-1][1]} · {kop}")
            else:
                while stapel and stapel[-1][0] >= niveau:
                    stapel.pop()
                stapel.append((niveau, kop))
            wachtend_opschrift = None
            continue
        if _is_titel(klasse, tekst):
            wachtend_opschrift = _norm(tekst)
            continue
        wachtend_opschrift = None
        if nummer is not None:
            tekstregels.append(tekst)
    beëindig()

    return Geparseerd(
        wet_id=wet_id,
        titel=titel,
        versie=_versie(h) or "onbekend",
        bron_url=bron_url or URL.format(id=wet_id),
        artikelen=artikelen,
        ruw=ruw,
        ruw_extensie="html",
        stijl="Art",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = URL.format(id=wet_id)
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
