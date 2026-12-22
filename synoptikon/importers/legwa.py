"""AU-WA: Western Australian Legislation (legislation.wa.gov.au, Parliamentary Counsel's Office), geconsolideerde tekst.

Id = `a<nummer>` uit `law_a726.html` (Sale of Goods Act 1895 = `a726`). De wetpagina noemt de huidige consolidatie
(`RedirectURL?OpenAgent&query=mrdoc_<n>.htm`, de rij met `class='current'`); die download is Word-HTML. Klassen:
`Heading2` (Part) en `Heading3` (Division) vormen het pad, `Heading5` is `<nummer>.<kop>` van een section;
`Subsection`, `Indenta`, `Indenti`, `Defstart`, `Normal`, `Heading4`-achtige tussenkoppen en `Footnotesection` (wijzigingsnoot)
leveren de tekst; inhoudsopgave (`TOC*`), `Ednotesection` en alles vanaf `nHeading2` (Notes) vallen weg.
Hergebruik: de site noemt in `robots.txt` niets (404); `Crawl-delay` is er niet, de importer wacht toch twee seconden
tussen de twee verzoeken. Auteursrecht: zie https://www.legislation.wa.gov.au/legislation/statutes.nsf/copyright.html.
"""
from __future__ import annotations

import html
import re
import time
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.legislation.wa.gov.au/legislation/statutes.nsf"
_TEKST = {"Subsection", "Indenta", "Indenti", "Indentii", "Defstart", "Normal", "Paragraph"}
_INSPRINGEN = {"Indenta": 1, "Indenti": 1, "Indentii": 2}


def _schoon(s: str) -> str:
    s = html.unescape(s).replace("\u2011", "-").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def _tekst(fragment: str) -> str:
    return re.sub(r"^(\([a-zA-Z0-9]+\))(?=\S)", r"\1 ", _schoon(re.sub(r"<[^>]+>", "", fragment)))


def _id(wet_id: str) -> str:
    if not re.fullmatch(r"a\d{1,7}", wet_id):
        raise ValueError(f"ongeldig WA-id {wet_id!r} (verwacht bijv. a726)")
    return wet_id


def huidig_document(pagina: str) -> str:
    """`mrdoc_<n>.htm` van de huidige consolidatie uit de wetpagina."""
    for rij in re.split(r"<tr>", pagina):
        if "class='current'" in rij and (m := re.search(r"query=(mrdoc_\d+\.htm)", rij)):
            return m.group(1)
    raise RuntimeError("WA-wetpagina: geen huidige consolidatie gevonden")


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    h = data.decode("utf-8", "replace")
    m = re.search(r"<title>\s*(.*?)\s*(?:\d\d-[a-z]\d-\d\d)?\s*(?:Xml)?\s*</title>", h, re.S | re.I)
    act = _tekst(m.group(1)) if m else ""
    b = h[h.find("<body"):]
    artikelen: list[Artikel] = []
    delen: list[str] = []
    huidig: dict | None = None

    def sluit() -> None:
        nonlocal huidig
        if huidig:
            artikelen.append(Artikel(nummer=huidig["nr"], tekst="\n\n".join(huidig["regels"]) or "(repealed)",
                                     opschrift=huidig["kop"], pad=huidig["pad"]))
        huidig = None

    for k in re.finditer(r'<p class="?([A-Za-z0-9]+)"?[^>]*>(.*?)</p>', b, re.S):
        klasse, inhoud = k.group(1), k.group(2)
        t = _tekst(inhoud)
        if klasse == "nHeading2":  # Notes (compilation table): einde van de wettekst
            break
        if not t or klasse.startswith("TOC") or klasse in ("Arrangement", "Ednotesection", "yFootnotesection"):
            continue
        if klasse == "Heading2":
            sluit()
            delen = [t]
        elif klasse == "Heading3":
            sluit()
            delen = delen[:1] + [t]
        elif klasse == "Heading5" and (n := re.match(r"(\d+[A-Z]*)\.\s*(.*)$", t)):
            sluit()
            huidig = {"nr": n.group(1), "kop": n.group(2) or None, "pad": " › ".join(delen) or None, "regels": []}
        elif huidig and klasse in _TEKST:
            huidig["regels"].append("    " * _INSPRINGEN.get(klasse, 0) + t)
        elif huidig and klasse in ("Footnotesection",) and t.startswith("["):
            continue
    sluit()
    if not artikelen:
        raise RuntimeError(f"WA-wet {wet_id}: geen sections gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or act or f"Western Australia {wet_id}",
                      versie=date.today().isoformat(), bron_url=bron_url or f"{BASIS}/law_{wet_id}.html",
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = f"{BASIS}/law_{_id(wet_id)}.html"
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
        doc = huidig_document(r.text)
        time.sleep(2)
        d = c.get(f"{BASIS}/RedirectURL?OpenAgent&query={doc}", follow_redirects=True)
        d.raise_for_status()
    return parse(d.content, wet_id, url, titel)
