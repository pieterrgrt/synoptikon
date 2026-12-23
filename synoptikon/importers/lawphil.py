"""PH: The Lawphil Project (lawphil.net, Arellano Law Foundation), wetten als HTML.

`https://lawphil.net/<pad>` geeft één wet in één pagina (Engels). De opmaak verschilt per document, dus de parser is
op tekstpatronen gebouwd: een alinea die met `Article N.`, `Art. N.` of `Section N.` begint (vaak vet) opent een
artikel; een gecentreerde alinea of een alinea met klasse `cb`/`c` (alleen hoofdletters of `BOOK`/`TITLE`/`CHAPTER`/
`ARTICLE`) is een kop en komt in het `pad`. Alle andere alinea's horen bij het lopende artikel. In de Grondwet van 1987
is `ARTICLE II` een kop en `Section 1.` het artikel: nummer `II.1` (Artikel I heeft geen secties: nummer `I`). In
de Civil Code en het Revised Penal Code is `Article 1.` het artikel (nummer `1`); `Article 2-A.` wordt `2-A`.

Voorwaarden (21-12-2026): geen robots.txt (404); licentie CC BY-NC 4.0, dus alleen niet-commercieel gebruik met
naamsvermelding (`bron_url` verwijst naar de pagina; zie `services/gegevensbronnen.py`). Een verzoek per seconde.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://lawphil.net/"
_ALINEA = re.compile(r"<p\b([^>]*)>(.*?)(?=<p\b|<a\s+name|<hr|</blockquote|</dir|<dir|\Z)", re.S | re.I)
_ARTIKEL = re.compile(r"^(?:Article|Art\.|Section|Sec\.)\s+(\d+(?:\s*-\s*[A-Z]{1,2})?)\s*\.?\s*(.*)$", re.S)
_KOP = re.compile(r"^(PRELIMINARY\s+(?:TITLE|ARTICLE)|BOOK|TITLE|CHAPTER|SUBTITLE|ARTICLE|PART|SECTION)\b", re.S)
_ROMEINS = re.compile(r"^ARTICLE\s+([IVXL]+)\b\s*(.*)$", re.S)
_OPSCHRIFT = re.compile(r"^(?:<i>)?\s*([^.]{2,120}?)\s*(?:</i>)?\s*\.?\s*[-–]\s*(.*)$", re.S)


def _schoon(inner: str) -> str:
    inner = re.sub(r"<br\s*/?>", " ", inner, flags=re.I)
    tekst = html.unescape(re.sub(r"<[^>]+>", " ", inner)).replace("\xa0", " ").replace("<?p>", " ")
    return re.sub(r"\s+", " ", tekst).strip()


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    grondwet = "CONSTITUTION" in pagina[:20000].upper() and bool(re.search(r"ARTICLE\s+[IVX]+<br", pagina))
    artikelen: list[Artikel] = []
    koppen: list[str] = []
    romeins = ""
    nummer = opschrift = pad = None
    alineas: list[str] = []
    gevonden_titel = None
    wacht_titel = False

    def sluit() -> None:
        nonlocal nummer, opschrift, pad, alineas
        if nummer is not None:
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(a for a in alineas if a) or "(geen tekst)",
                                     opschrift=opschrift, pad=pad))
        nummer = opschrift = pad = None
        alineas = []

    for m in _ALINEA.finditer(pagina):
        attrs, inner = m.group(1), m.group(2)
        tekst = _schoon(inner)
        if not tekst:
            continue
        gecentreerd = bool(re.search(r'align="?center|class="(?:cb|c)"', attrs, re.I))
        if gevonden_titel is None and re.search(r"CONSTITUTION|AN ACT|REPUBLIC ACT", tekst.upper()) and gecentreerd is not None:
            gevonden_titel = tekst
        if grondwet:
            r = _ROMEINS.match(tekst)
            if r and gecentreerd:
                sluit()
                romeins = r.group(1)
                koppen = [f"ARTICLE {romeins}" + (f". {r.group(2).strip()}" if r.group(2).strip() else "")]
                if "<b>Section" not in pagina[m.end(): m.end() + 400]:  # artikel zonder secties (Art. I)
                    nummer, opschrift, pad = romeins, None, None
                    alineas = []
                    pad = None
                continue
            a = re.match(r"^Section\s+(\d+)\s*\.\s*(.*)$", tekst, re.S)
            if a:
                sluit()
                nummer, opschrift, pad = f"{romeins}.{a.group(1)}", None, koppen[0] if koppen else None
                alineas = [a.group(2).strip()]
                continue
            if nummer is not None and not gecentreerd:
                alineas.append(tekst)
            continue
        a = _ARTIKEL.match(tekst)
        if a and not gecentreerd:
            sluit()
            nummer = re.sub(r"\s*-\s*", "-", a.group(1))
            rest = a.group(2).strip()
            kopje = None
            o = _OPSCHRIFT.match(rest)
            if o and len(o.group(1).split()) <= 14 and ("<i>" in inner or "-" in rest[:130]):
                kopje, rest = o.group(1).strip(), o.group(2).strip()
            opschrift, pad = kopje, " › ".join(koppen) or None
            alineas = [rest]
        elif gecentreerd and _KOP.match(tekst):
            sluit()
            woord = tekst.split()[0]
            rang = ["BOOK", "PRELIMINARY", "PART", "TITLE", "SUBTITLE", "CHAPTER", "SECTION"]
            niveau = rang.index(woord) if woord in rang else 3
            koppen = [k for k in koppen if (rang.index(k.split()[0]) if k.split()[0] in rang else 3) < niveau] + [tekst]
            wacht_titel = len(tekst) <= 25  # alleen "BOOK ONE": de titel staat in de volgende alinea
        elif gecentreerd and tekst.isupper() and koppen and wacht_titel:
            sluit()
            koppen[-1] = f"{koppen[-1]}. {tekst}"
            wacht_titel = False
        elif nummer is not None and not gecentreerd:
            alineas.append(tekst)
    sluit()
    dubbel: dict[str, int] = {}
    for art in artikelen:  # sommige pagina's herhalen een nummer (aanhangsel); houd de eerste, nummer de rest
        dubbel[art.nummer] = dubbel.get(art.nummer, 0) + 1
        if dubbel[art.nummer] > 1:
            art.nummer = f"{art.nummer}#{dubbel[art.nummer]}"
    return Geparseerd(wet_id=wet_id, titel=titel or gevonden_titel or wet_id, versie=date.today().isoformat(),
                      bron_url=bron_url or BASIS + wet_id, artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = BASIS + wet_id
    with client(timeout=120.0) as c:
        r = c.get(url, follow_redirects=True)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
