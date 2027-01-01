"""AU-TAS: Tasmanian Legislation Online (legislation.tas.gov.au, Office of Parliamentary Counsel), geldende tekst.

Id = `act-<jaar>-<nummer>` (Sale of Goods Act 1896 = `act-1896-014`). Pagina: `/view/whole/html/inforce/current/<id>`,
de hele geldende wet in één HTML-bestand. Opbouw: `PartHeadingParagraph` (Part) en `DivisionHeadingParagraph` voor het
pad; elke section begint met `<P class="HeadingParagraph">` (`<B>1.</B> <B>Short title</B>`); daarna volgen
`FlatParagraph`/`Paragraph`-blokken (met `(1)`-nummering, definities en wijzigingsnoten `history-note`) tot de volgende
kop of het volgende hoofdstuk. Strafbepalingen staan in een
`<DIV class="Paragraph">` midden in de section, tabellen in `table-responsive`; beide horen bij de tekst. Sections van een
bijlage (anker `JS1@GS5@EN`, zoals het hele Criminal Code) krijgen het nummer `Sch 1 s 5`; andere tekst uit bijlagen (losse
clausules, tabellen) wordt niet ingelezen. Een langer anker is een section die de wet citeert om in een andere wet te voegen. robots.txt (22-12-2026): alleen `/admin/` uitgesloten; geen Crawl-delay.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.legislation.tas.gov.au/view/whole/html/inforce/current"


def _schoon(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(s).replace("\xa0", " ")).strip()


def _id(wet_id: str) -> str:
    if not re.fullmatch(r"act-\d{4}-\d{2,3}[A-Z]?", wet_id):
        raise ValueError(f"ongeldig TAS-id {wet_id!r} (verwacht bijv. act-1896-014)")
    return wet_id


def _blokken(fragment: str) -> list[str]:
    fragment = re.sub(r'<span class="view-history-note[^>]*>.*?</span>', "", fragment, flags=re.S | re.I)
    fragment = re.sub(r"</?(?:blockquote|p|div|table|tr|td|hr)\b[^>]*>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    regels = [_schoon(re.sub(r"<[^>]+>", "", r)) for r in fragment.split("\n")]
    return [r for r in regels if r]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    h = data.decode("utf-8", "replace")
    i = h.find('class="content"')
    if i < 0:
        raise RuntimeError(f"Tasmaanse wet {wet_id}: geen inhoud gevonden")
    b = h[i:]
    b = re.split(r'<div id="push"|<footer\b', b, maxsplit=1)[0]  # wat volgt is de voet van de site
    m = re.search(r"TopHeadingSpan'>([^<]*)<", b)
    act = _schoon(m.group(1)) if m else ""
    # splits op de koppen van sections en delen
    delen = re.split(r"(?=<P class=\"HeadingParagraph\">|<blockquote class=\"(?:Part|Division)HeadingParagraph\">)", b, flags=re.I)
    artikelen: list[Artikel] = []
    bijlage = part = div = None
    for d in delen:
        if re.match(r'<blockquote class="PartHeadingParagraph"', d, re.I):
            part, div = _schoon(re.sub(r"<[^>]+>", "", d.split("</blockquote>")[0])), None
            if re.search(r'name="JS\w*@EN"', d.split("</blockquote>")[0]):  # de kop van de bijlage zelf
                bijlage, part = part, None
            continue
        if re.match(r'<blockquote class="DivisionHeadingParagraph"', d, re.I):
            div = _schoon(re.sub(r"<[^>]+>", "", d.split("</blockquote>")[0]))
            continue
        k = re.match(r'<P class="HeadingParagraph">(.*?)</P>(.*)$', d, re.S | re.I)
        if not k:
            continue
        kop = _schoon(re.sub(r"<[^>]+>", " ", k.group(1)))
        anker = re.search(r'name="([^"]+)"', k.group(1))
        eigen = re.fullmatch(r"(?:JS(\w*)@)?GS\d+[A-Z]*@EN", anker.group(1)) if anker else None
        if anker and not eigen:  # geciteerd: een section die in een andere wet komt
            if anker.group(1).startswith("GS") and artikelen:  # in een section van deze wet; anders in een bijlage
                artikelen[-1].tekst += "\n\n" + "\n\n".join([kop, *_blokken(k.group(2))])
            continue
        n = re.match(r"(\d+[A-Z]*)\.\s*(.*)$", kop)
        if not n:
            continue
        regels = _blokken(k.group(2))
        in_bijlage = eigen is not None and eigen.group(1) is not None
        voor = f"Sch {eigen.group(1)} s ".replace("  ", " ") if in_bijlage else ""
        artikelen.append(Artikel(nummer=voor + n.group(1), tekst="\n\n".join(regels) or "(repealed)", opschrift=n.group(2) or None,
                                 pad=" › ".join(x for x in (bijlage if in_bijlage else None, part, div) if x) or None))
    if not artikelen:
        raise RuntimeError(f"Tasmaanse wet {wet_id}: geen sections gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or act or f"Tasmanië {wet_id}", versie=date.today().isoformat(),
                      bron_url=bron_url or f"{BASIS}/{wet_id}", artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = f"{BASIS}/{_id(wet_id)}"
    with client(timeout=120.0) as c:
        r = c.get(url, follow_redirects=True)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
