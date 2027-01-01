"""AU-QLD: Queensland Legislation (legislation.qld.gov.au, Office of the Queensland Parliamentary Counsel), geldende tekst.

Id = document-id van de site, bijvoorbeeld `act-1974-075` (Limitation of Actions Act 1974); wetten zonder nummer hebben
letters (`act-1995-lra`, Law Reform Act 1995). De tekst komt uit de
weergave van de hele wet (`/view/whole/html/inforce/current/<id>`); die staat in `<div id="fragview">`. Per section een
`<P class="HeadingParagraph">` met het nummer in `HeadingStyle` en de kop in `HeadingName`. Koppen van Chapter, Part,
Division en Subdivision (`…HeadingParagraph` met een anker `ch.1`, `pt.3-div.2` …) vormen samen het `pad`. De
wijzigingsgeschiedenis per bepaling (`view-history-note`) valt weg. Sections van een schedule (anker
`sch.1-sec.5`, zoals het hele Criminal Code) krijgen het nummer `Sch 1 s 5`; andere tekst uit schedules wordt niet ingelezen. `versie` is de datum van ophalen: de pagina is de geldende
versie op die dag.

robots.txt (22-12-2026): `User-agent: *` sluit alleen /admin/, /view/html/compare/ en /view/pdf/ uit. Licentie: CC BY 4.0
(© State of Queensland, Office of the Queensland Parliamentary Counsel), zie https://www.legislation.qld.gov.au/copyright.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.legislation.qld.gov.au/view/whole/html/inforce/current"
_NIVEAU = {"ch": 0, "pt": 1, "div": 2, "sdiv": 3}
_KOP = re.compile(r'<(?:p|div) class="(Chapter|Part|Other|Schedule)HeadingParagraph"[^>]*>(.*?)</p>', re.S | re.I)
_SECTIE = re.compile(r'<P class="HeadingParagraph"[^>]*>(.*?)</P>', re.S | re.I)
_VERVALLEN = re.compile(r"\[(?:Expired|Repealed|Omitted|Relocated)\]$", re.I)
_GESCHIEDENIS = re.compile(r'<BLOCKQUOTE class="view-history-note history-note">.*?</BLOCKQUOTE>', re.S | re.I)


def _tekst(fragment: str) -> str:
    """HTML naar tekst; elk blok (`<blockquote>`, `<p>`, `<br>`) begint een nieuwe regel."""
    s = re.sub(r"\s+", " ", fragment)  # regeleinden in de bron zijn opmaak, geen alinea's
    s = re.sub(r'(<span class="ListNumber">[^<]*</span>)', r"\1 ", s, flags=re.I)  # "(1)The" → "(1) The"
    s = re.sub(r"<(?:blockquote|p|br)\b[^>]*>", "\n", s, flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    return "\n".join(r for r in (re.sub(r" +", " ", x).strip() for x in s.split("\n")) if r)


def _id(wet_id: str) -> str:
    if not re.fullmatch(r"(?:act|sl)-\d{4}-(?:\d{3,4}|[a-z]+)", wet_id):
        raise ValueError(f"ongeldig Queensland-id {wet_id!r} (verwacht bijv. act-1974-075)")
    return wet_id


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    h = data.decode("utf-8", "replace")
    m = re.search(r'<h1 class="title">\s*(.*?)\s*</h1>', h, re.S | re.I)
    act = _tekst(m.group(1)) if m else ""
    start = h.find('<div id="fragview">')
    if start < 0:
        raise RuntimeError(f"Queensland-wet {wet_id}: geen wettekst gevonden")
    eind = h.find('<div id="push">', start)
    h = _GESCHIEDENIS.sub("", h[start:eind if eind > 0 else None])

    # Alle koppen in volgorde: (positie, soort, inhoud, einde van de kop)
    koppen = [(k.start(), k.group(1).lower(), k.group(2), k.end()) for k in _KOP.finditer(h)]
    koppen += [(s.start(), "sectie", s.group(1), s.end()) for s in _SECTIE.finditer(h)]
    koppen.sort()

    artikelen: list[Artikel] = []
    pad: list[str | None] = [None] * len(_NIVEAU)
    waar: str | None = None  # in welke bijlage het laatste artikel staat; None = de Act zelf
    bijlage: list[tuple[str, str]] = []  # (anker, kop) van de bijlage en de koppen daarbinnen
    for i, (pos, soort, inhoud, einde) in enumerate(koppen):
        anker = re.search(r'name="([^"]+)"', inhoud)
        if soort == "schedule":
            bijlage = [(anker.group(1) if anker else "sch", _tekst(inhoud))]
            continue
        if bijlage and soort != "sectie":  # koppen in een bijlage: het anker noemt alle bovenliggende koppen
            naam = anker.group(1) if anker else bijlage[0][0]
            while len(bijlage) > 1 and not naam.startswith(bijlage[-1][0] + "-"):
                bijlage.pop()
            bijlage.append((naam, _tekst(inhoud)))
            continue
        if soort != "sectie":
            laatste = anker.group(1).rsplit("-", 1)[-1].split(".")[0] if anker else "pt"
            n = _NIVEAU.get(laatste, 1)
            pad[n:] = [_tekst(inhoud)] + [None] * (len(_NIVEAU) - n - 1)
            continue
        nr = re.search(r'class="HeadingStyle"[^>]*>(.*?)</B>', inhoud, re.S | re.I)
        kop = re.search(r'class="HeadingName"[^>]*>(.*?)</span>', inhoud, re.S | re.I)
        nummer, plek = _tekst(nr.group(1)) if nr else "", [p for p in pad if p]
        eigen = bool(nummer)
        if bijlage:
            m = re.match(r"(Sch|Att|App)[a-z]*(?: (\d+[A-Z]*))?", bijlage[0][1])  # Schedule 1, Attachment 1, Appendix
            sch = " ".join(x for x in m.groups() if x) if m else "Sch"
            eigen = eigen and bool(anker and re.fullmatch(r"sch(?:\.\w+)?-sec\.\w+", anker.group(1)))
            nummer, plek = f"{sch} s {nummer}" if eigen else sch, [t for _, t in bijlage]
        if not eigen:
            # Een kop zonder eigen nummer, een genummerde clausule (`sch.1-sec.1-oc.2`) of een citaat: met de tekst erachter
            # bij het voorgaande artikel. Is dat er niet (een bijlage met alleen eedsformules), dan samen één artikel `Sch 1`.
            stuk = _tekst(inhoud[:nr.end()] + " " + inhoud[nr.end():] if nr else inhoud)
            stuk = "\n".join(x for x in (stuk, _tekst(h[einde:koppen[i + 1][0] if i + 1 < len(koppen) else len(h)])) if x)
            if artikelen and waar == (bijlage[0][0] if bijlage else None):
                artikelen[-1].tekst += "\n" + stuk
            elif bijlage and stuk:
                artikelen.append(Artikel(nummer=nummer, tekst=stuk, opschrift=None, pad=" › ".join(plek) or None))
                waar = bijlage[0][0]
            continue
        volgende = koppen[i + 1][0] if i + 1 < len(koppen) else len(h)
        tekst = _tekst(h[einde:volgende])
        opschrift = _tekst(kop.group(1)) if kop else None
        artikelen.append(Artikel(nummer=nummer, tekst=tekst or "(repealed)", opschrift=opschrift,
                                 pad=" › ".join(plek) or None))
        waar = bijlage[0][0] if bijlage else None
    if not artikelen:
        raise RuntimeError(f"Queensland-wet {wet_id}: geen sections gevonden")
    # Een vervallen nummer dat opnieuw is gebruikt staat er twee keer; alleen de geldende section telt dan.
    geldend = {a.nummer for a in artikelen if not _VERVALLEN.match(a.opschrift or "")}
    artikelen = [a for a in artikelen if a.nummer not in geldend or not _VERVALLEN.match(a.opschrift or "")]
    return Geparseerd(wet_id=wet_id, titel=titel or act or f"Queensland {wet_id}", versie=date.today().isoformat(),
                      bron_url=bron_url or f"{BASIS}/{wet_id}", artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = f"{BASIS}/{_id(wet_id)}"
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
