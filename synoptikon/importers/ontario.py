"""CA-ON: Ontario e-Laws (ontario.ca/laws), de officiële geconsolideerde wetten van de provincie.

Id = de e-Laws-code van een statute, bijvoorbeeld `90b16` (Business Corporations Act, R.S.O. 1990, c. B.16) of `02l24`
(Limitations Act, 2002). De pagina's op `/laws/statute/<id>` zijn een JavaScript-app; de tekst zelf komt uit de
JSON-API van de app: `/laws/api/v2/legislation/en/doc-search/statute/<id>`. Het veld `content` is Word-HTML met één
`<p class="…">` per alinea (niet altijd netjes gesloten, dus er wordt op `<p` gesplitst). Klassen: `headnote` (kantkop van
het artikel), `section` (begint met `<b>nummer</b>`), `subsection`, `paragraph`, `subpara`, `subsubpara`, `definition`
en `paranoindt` zijn de tekst; `partnum` (en `heading1`) zijn het pad. Alles wat nog niet in werking is getreden (`Pnote`
en de `Y…`-klassen: vervangende tekst “op een dag te bepalen”), de bronvermelding (`<span class="citation">` aan het
eind van een alinea), de inhoudsopgave, de voetnoten en wat na `SCHEDULE` komt (bijlagen, tabellen) valt weg.
Een ingetrokken artikel krijgt de tekst `(repealed)`. `versie` is `dateFrom` (de dag waarop de huidige consolidatie
begint); ontbreekt die, dan de datum van ophalen.

robots.txt (22-12-2026): `User-agent: *`, `Crawl-delay: 1`; `/laws/` is niet uitgesloten (wel `/core/`, `/node/`,
`/search/search-results/`). De standaardpauze van `importers/http.py` is 1 s per host.
"""
from __future__ import annotations

import html
import json
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.ontario.ca/laws"
API = f"{BASIS}/api/v2/legislation/en/doc-search/statute"
_INSPRINGEN = {"subsection": 0, "paragraph": 1, "definition": 1, "subpara": 2, "subsubpara": 3}
_TEKST = {"section", "subsection", "paragraph", "subpara", "subsubpara", "definition", "paranoindt"}
_PADKOP = {"partnum", "heading1"}


def _schoon(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(s).replace("\xa0", " ")).strip()


def _tekst(fragment: str) -> str:
    """Tekst van een alinea zonder bronvermelding (alles vanaf de eerste `citation`-span) en zonder tags."""
    fragment = re.split(r'<span class="citation">', fragment, maxsplit=1)[0]
    fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    return _schoon(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", fragment, flags=re.I)))


def _id(wet_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9]{4,8}", wet_id):
        raise ValueError(f"ongeldig Ontario-id {wet_id!r} (verwacht bijv. 90b16 of 02l24)")
    return wet_id


def parse(data: bytes | str, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    """`data` is de JSON van de e-Laws-API (bytes of tekst)."""
    d = json.loads(data)
    inhoud = d.get("content")
    if not isinstance(inhoud, str) or not inhoud:
        raise RuntimeError(f"Ontario-wet {wet_id}: geen wettekst gevonden ({d.get('message') or 'leeg antwoord'})")
    inhoud = re.sub(r"<table\b.*?</table>", "", inhoud, flags=re.S | re.I)
    begin = re.search(r'<p class="(?:headnote|section)"', inhoud)
    delen = re.split(r"(?=<p[ >])", inhoud[begin.start():] if begin else inhoud)
    artikelen: list[Artikel] = []
    deel = kop = opschrift = None
    huidig: dict | None = None

    def sluit() -> None:
        nonlocal huidig
        if huidig:
            artikelen.append(Artikel(nummer=huidig["nr"], tekst="\n\n".join(huidig["regels"]) or "(repealed)",
                                     opschrift=huidig["kop"], pad=huidig["pad"]))
        huidig = None

    for blok in delen:
        k = re.match(r'<p class="([^"]*)"', blok)
        if not k:
            continue
        klasse = k.group(1).split()[0] if k.group(1).split() else ""
        if klasse == "schedule":
            break
        if klasse == "headnote":
            sluit()
            opschrift = _tekst(blok) or opschrift
        elif klasse in _PADKOP and (t := _tekst(blok)):
            sluit()
            if klasse == "partnum":
                deel, kop = t, None
            else:
                kop = t
        elif klasse == "section":
            n = re.search(r"<b>\s*([0-9]+(?:\.[0-9]+)*[A-Za-z]?)\s*</b>", blok)
            if not n:
                continue
            sluit()
            rest = _tekst(blok[n.end():])
            if re.match(r"repealed\b", rest, re.I):
                rest = ""
            huidig = {"nr": n.group(1), "kop": opschrift, "pad": " › ".join(x for x in (deel, kop) if x) or None,
                      "regels": [rest] if rest else []}
            opschrift = None
        elif huidig and klasse in _TEKST and (t := _tekst(blok)):
            huidig["regels"].append("    " * _INSPRINGEN.get(klasse, 0) + t)
    sluit()
    if not artikelen:
        raise RuntimeError(f"Ontario-wet {wet_id}: geen sections gevonden")
    versie = (d.get("dateFrom") or "")[:10] or date.today().isoformat()
    return Geparseerd(wet_id=wet_id, titel=titel or d.get("title") or f"Ontario {wet_id}", versie=versie,
                      bron_url=bron_url or f"{BASIS}/statute/{wet_id}", artikelen=artikelen,
                      ruw=data if isinstance(data, bytes) else data.encode(), ruw_extensie="json")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(f"{API}/{_id(wet_id)}")
        r.raise_for_status()
    return parse(r.content, wet_id, f"{BASIS}/statute/{wet_id}", titel)
