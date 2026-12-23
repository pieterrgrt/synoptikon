"""CA-NL: Statutes of Newfoundland and Labrador (House of Assembly, assembly.nl.ca), officiële geconsolideerde tekst.

Id = bestandsnaam zonder `.htm`, bijvoorbeeld `l16-1` (Limitations Act, SNL1995 c. L-16.1) of `s06` (Sale of Goods Act,
RSNL1990 c. S-6). De pagina is Word-HTML (Windows-1252) met per wet één bestand; de alinea's (`<p class="…">`) zijn
niet gesloten, dus er wordt op `<p` gesplitst. Klassen: `Sidenote` (kop van het artikel), `Section` (begint met het
nummer, bijv. `2.1`), `Subsection`, `Paragraph`, `Subparagraph`, `Clause`, `Definition`, `SecSubCont` en `ParaCont`
(doorlopende tekst) vormen de tekst; `Part` is het pad; `RSN` (bronvermelding) en de inhoudsopgave (`AnalysisPara`)
vallen weg. Gewijzigde bepalingen (`AmdSection` …) worden als tekst meegenomen. `versie` is de datum van ophalen: de
wet noemt geen consolidatiedatum anders dan `Amended:`.

robots.txt (22-12-2026): `User-agent: *` / `Disallow: /search`; verder alles toegestaan.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.assembly.nl.ca/legislation/sr/statutes"
_INSPRINGEN = {"Subsection": 0, "Paragraph": 1, "Definition": 1, "Subparagraph": 2, "Clause": 3, "ParaCont": 1}
_TEKST = {"Section", "Subsection", "Paragraph", "Subparagraph", "Clause", "Definition", "SecSubCont", "ParaCont",
          "AmdSection", "AmdSubsection", "AmdParagraph"}


def _schoon(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(s).replace("\xa0", " ")).strip()


def _tekst(fragment: str) -> str:
    return _schoon(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", re.sub(r"<!--.*?-->", "", fragment, flags=re.S), flags=re.I)))


def _id(wet_id: str) -> str:
    if not re.fullmatch(r"[a-z]\d{2}(?:-\d+)?", wet_id):
        raise ValueError(f"ongeldig NL-id {wet_id!r} (verwacht bijv. l16-1 of s06)")
    return wet_id


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    h = data.decode("cp1252", "replace")
    m = re.search(r"<title>\s*(.*?)\s*</title>", h, re.S | re.I)
    kop = _tekst(m.group(1)) if m else ""
    tm = re.match(r"(?:R?SNL\d{4})\s+CHAPTER\s+\S+\s+-\s+(.*)$", kop)
    act = (tm.group(1) if tm else kop).strip()
    start = re.search(r'<div class="(?:Word)?Section3"', h)
    if not start:
        raise RuntimeError(f"Newfoundland-wet {wet_id}: geen wettekst gevonden")
    delen = re.split(r"(?=<p[ >])", h[start.start():])
    artikelen: list[Artikel] = []
    pad = None
    huidig: dict | None = None
    opschrift = None

    def sluit() -> None:
        nonlocal huidig
        if huidig:
            artikelen.append(Artikel(nummer=huidig["nr"], tekst="\n\n".join(huidig["regels"]) or "(repealed)",
                                     opschrift=huidig["kop"], pad=huidig["pad"]))
        huidig = None

    for d in delen:
        k = re.match(r'<p class="?([A-Za-z0-9]+)', d)
        if not k:
            continue
        klasse, t = k.group(1), _tekst(d)
        if not t:
            continue
        if klasse == "Part":
            sluit()
            pad = t
        elif klasse == "Sidenote":
            sluit()
            opschrift = t
        elif klasse in ("Section", "AmdSection") and (n := re.match(r"(\d+(?:\.\d+)?[A-Za-z]?)\.\s*(.*)$", t)):
            sluit()
            huidig = {"nr": n.group(1), "kop": opschrift, "pad": pad, "regels": [n.group(2)] if n.group(2) else []}
            opschrift = None
        elif huidig and klasse in _TEKST:
            huidig["regels"].append("    " * _INSPRINGEN.get(klasse, 0) + t)
    sluit()
    if not artikelen:
        raise RuntimeError(f"Newfoundland-wet {wet_id}: geen sections gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or act or f"Newfoundland and Labrador {wet_id}",
                      versie=date.today().isoformat(), bron_url=bron_url or f"{BASIS}/{wet_id}.htm",
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = f"{BASIS}/{_id(wet_id)}.htm"
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
