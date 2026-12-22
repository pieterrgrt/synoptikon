"""JE: Jersey Legal Information Board (jerseylaw.je), de geconsolideerde Current Laws als HTML.

`https://www.jerseylaw.je/laws/current/{id}` (bijv. `L_18_1993` voor de Wills and Successions (Jersey) Law 1993) geeft
de officiële geconsolideerde tekst van een Law als één HTML-pagina. De site is officieel voor de Legislation (Jersey)
Law 2021. Id's zijn `L_<nummer>_<jaar>`; de zoekpagina linkt naar `/laws/current/Pages/L_<nummer>_<jaar>.aspx`, dat
doorverwijst naar de leesbare URL zonder `Pages` en `.aspx`.

robots.txt van www.jerseylaw.je (22-12-2026) staat `/laws/current/` toe; uitgesloten zijn onder meer de oude
versies (`/laws/revised/`, `/laws/enacted/`, `/laws/currentarchive/`) en de rechtspraak. De Current Laws vallen onder
de Open States Assembly Licence (OSAL-J) v1, zie https://statesassembly.je/open-licence; de copyrightpagina vraagt voor
bulkgebruik om een verzoek per e-mail in plaats van het scrapen van de zoekpagina's. Daarom halen we alleen de
kernwetten op en gebruiken we voor de dekkingslijst de zoek-API (zie `jersey_register.py`).

Opbouw: na het anker `Start_Body` staat de omslag (korte titel, lange titel, Commencement) en daarna de indeling
(`iLAWS200PartHeading` › `iLAWS210PartSubHeading` › `iLAWS211DivisionHeading`) en de artikelen. Een artikel is een
`<p class="iLAWS300Article">` met `<span class="iLAWS914ArticleNumber">` en het opschrift in dezelfde alinea; de tekst
staat in volgende `<p>`-blokken: genummerde leden (`iLAWS310Paragraph`), ongenummerde alinea's
(`iLAWS301Paragraphunnumbered`), voortlopende tekst (`iLAWS311ParagraphContinued`) en ingesprongen subleden
(`iLAWS320SubParagraph`) en clausules (`iLAWS330Clause`). Verwijzingen naar eindnoten (`<a href="#_edn…">[1]</a>`)
vallen weg. De eindnoten (`Endnotes`) en de schedules (vanaf `iLAWS400ScheduleHeading`) blijven erbuiten.
"""
from __future__ import annotations

import html as htmllib
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.jerseylaw.je/laws/current/"

_BLOK = re.compile(r'<p\s+class="([^"]+)"[^>]*>(.*?)</p>', re.S | re.I)
_EINDNOOT_ANKER = re.compile(r'<a\b[^>]*href="#_edn\d+"[^>]*>.*?</a>', re.S | re.I)
_ARTIKELNR = re.compile(r'<span class="iLAWS914ArticleNumber">(.*?)</span>', re.S | re.I)
_TITEL = re.compile(r'<h1[^>]*class="LawTitleH1"[^>]*>(.*?)</h1>', re.S | re.I)
_VERSIE = re.compile(r'<h2[^>]*(?:id="[^"]*LawEffectiveDates"|class="LawEffectiveDates")[^>]*>(.*?)</h2>', re.S | re.I)
_VANAF = re.compile(r"Showing the law from\s+(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", re.I)

_MAANDEN = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_KOPNIVEAU = {"iLAWS200PartHeading": 1, "iLAWS210PartSubHeading": 2, "iLAWS211DivisionHeading": 3}


def _tekst(html: str) -> str:
    """Inline tekst van een HTML-fragment, zonder eindnootverwijzingen en met genormaliseerde witruimte."""
    fragment = _EINDNOOT_ANKER.sub("", html)
    fragment = re.sub(r"<br\s*/?>", " ", fragment, flags=re.I)
    tekst = htmllib.unescape(re.sub(r"<[^>]+>", "", fragment))
    return re.sub(r"\s+", " ", tekst.replace("\xa0", " ")).strip()


def _datum(html: str) -> str:
    m = _VERSIE.search(html)
    if m:
        d = _VANAF.search(_tekst(m.group(1)))
        if d and d.group(2).lower() in _MAANDEN:
            return date(int(d.group(3)), _MAANDEN[d.group(2).lower()], int(d.group(1))).isoformat()
    # oudere pagina's noemen de stand in iLAWS102VersionCommencement
    for m in re.finditer(r"Showing the law from\s+(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", _tekst(html), re.I):
        if m.group(2).lower() in _MAANDEN:
            return date(int(m.group(3)), _MAANDEN[m.group(2).lower()], int(m.group(1))).isoformat()
    return "onbekend"


def _titel(html: str) -> str:
    m = _TITEL.search(html)
    if m:
        t = _tekst(m.group(1))
        if t:
            return t
    m = re.search(r'<p class="iLAWS120ShortTitleContents"[^>]*>(.*?)</p>', html, re.S | re.I)
    return _tekst(m.group(1)) if m else "Jersey Law"


def _niveau(cls: str) -> int:
    if "SubParagraph" in cls:
        return 1
    if "Clause" in cls:
        return 2
    if "SubSub" in cls or "Item" in cls:
        return 3
    return 0


def _slot(artikel: Artikel, blokken: list[str]) -> None:
    artikel.tekst = "\n\n".join(b for b in blokken if b) or "(repealed)"


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    html = data.decode("utf-8", errors="replace")
    start = html.find("Start_Body")
    if start < 0:
        start = 0
    eind = len(html)
    for markering in ('name="Endnotes"', "iLAWS600EndnotesTitle", '<p class="iLAWS400ScheduleHeading"'):
        i = html.find(markering, start)
        if 0 <= i < eind:
            eind = i
    body = html[start:eind]

    pad: list[str] = []
    artikelen: list[Artikel] = []
    huidig: Artikel | None = None
    blokken: list[str] = []
    alinea: list[str] = []

    def sluit_alinea() -> None:
        if alinea:
            blokken.append("\n".join(alinea))
            alinea.clear()

    def sluit_artikel() -> None:
        nonlocal huidig
        if huidig is not None:
            sluit_alinea()
            _slot(huidig, blokken)
            huidig = None
            blokken.clear()

    for m in _BLOK.finditer(body):
        cls, inner = m.group(1), m.group(2)
        if cls in _KOPNIVEAU:
            sluit_artikel()
            kop = _tekst(inner)
            if kop:
                niveau = _KOPNIVEAU[cls]
                pad = pad[: niveau - 1] + [kop]
            continue
        if cls == "iLAWS300Article":
            sluit_artikel()
            zonder_noten = _EINDNOOT_ANKER.sub("", inner)
            nr = _ARTIKELNR.search(zonder_noten)
            if not nr:
                continue
            nummer = _tekst(nr.group(1)).replace(" ", "")
            opschrift = _tekst(zonder_noten[nr.end():]) or None
            huidig = Artikel(nummer=nummer, tekst="", opschrift=opschrift, pad=" › ".join(pad) or None)
            artikelen.append(huidig)
            continue
        if not cls.startswith("iLAWS3") or huidig is None:
            continue
        tekst = _tekst(inner)
        if not tekst:
            continue
        niveau = _niveau(cls)
        if niveau == 0 and not cls.endswith("Continued"):
            sluit_alinea()
            alinea.append(tekst)
        else:
            if not alinea:
                alinea.append(tekst)
            else:
                alinea.append("    " * niveau + tekst)
    sluit_artikel()

    return Geparseerd(
        wet_id=wet_id,
        titel=titel or _titel(html),
        versie=_datum(html),
        bron_url=bron_url or BASIS + wet_id,
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="html",
    )


def _haal(url: str) -> bytes:
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = BASIS + wet_id
    return parse(_haal(url), wet_id, url, titel)
