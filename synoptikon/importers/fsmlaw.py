"""FM: FSM Legal Information System (fsmlaw.org), de Constitution en de FSM Code (uitgave 2014) als HTML.

`/fsm/constitution/constitution.htm` is de hele grondwet zonder aantekeningen (`ARTICLE IV`, `Section 3. …`; hier
artikel `4.3`). De code staat per hoofdstuk in `/fsm/code/title34/T34_Ch01.htm`; de index is
`/fsm/code/indexcode2014.html`. Een hoofdstuk begint met een inhoudsopgave, daarna `§ 101. Opschrift.` met de tekst.
Bron- en kruisverwijzingen, redactienoten en rechtspraakaantekeningen vallen weg. robots.txt (23-12-2026):
`Crawl-delay: 30`; de teksten zijn volgens de site publiek domein.
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://fsmlaw.org/fsm/"
VERSIE = "2014-01-01"  # uitgave van de code
_BLOK = re.compile(r"(?i)</div>|</p>|<br\s*/?>|</h\d>|</tr>|<p\b[^>]*>")
_SECTIE = re.compile(r"^§\s*(\d+[A-Z]?)\s*\.\s*(.*)$")
_NOOT = re.compile(r"^(Source|Cross-references?|Editor['’]s notes?|Case annotations?|Annotations?)\b", re.I)
_TUSSENKOP = re.compile(r"^(SUBCHAPTER|Subchapter)\s+[IVXL\d]+\b")
_ROMEINS = {"I": 1, "V": 5, "X": 10}


def _regels(pagina: str) -> list[str]:
    begin = pagina.lower().find("<body")
    regels = (" ".join(html.unescape(re.sub(r"<[^>]+>", "", x.replace("\n", " "))).replace("\xa0", " ").split())
              for x in _BLOK.split(pagina[max(begin, 0):]))
    return [r for r in regels if r]


def _arabisch(romeins: str) -> int:
    w = [_ROMEINS[c] for c in romeins]
    return sum(-v if i + 1 < len(w) and w[i + 1] > v else v for i, v in enumerate(w))


def grondwet(pagina: str) -> list[Artikel]:
    uit: list[tuple[str, str, list[str]]] = []
    deel = pad = None
    open_kop = False
    for regel in _regels(pagina):
        if m := re.fullmatch(r"ARTICLE\s+([IVX]+)", regel):
            deel, pad, open_kop = _arabisch(m.group(1)), regel, True
        elif open_kop:
            pad, open_kop = f"{pad} {regel}", False
        elif deel and (m := re.match(r"^Section\s+(\d+)\.\s*(.*)$", regel)):
            uit.append((f"{deel}.{m.group(1)}", pad, [m.group(2)] if m.group(2) else []))
        elif uit:
            uit[-1][2].append(regel)
    return [Artikel(nummer=n, tekst="\n\n".join(t), pad=p) for n, p, t in uit if t]


def hoofdstuk(pagina: str, pad: str | None = None) -> list[Artikel]:
    uit: dict[str, Artikel] = {}
    nummer = opschrift = None
    tekst: list[str] = []

    def sluit() -> None:
        nonlocal nummer, tekst
        if nummer is not None and tekst:
            uit[nummer] = Artikel(nummer=nummer, tekst="\n\n".join(tekst), opschrift=opschrift, pad=pad)
        nummer, tekst = None, []

    for regel in _regels(pagina):
        if m := _SECTIE.match(regel):
            sluit()
            nummer = m.group(1)
            kop, _, rest = m.group(2).partition(". ")
            opschrift = kop.rstrip(".") or None
            if rest:
                tekst.append(rest)
        elif _NOOT.match(regel) or _TUSSENKOP.match(regel):
            sluit()
        elif nummer is not None:
            tekst.append(regel)
    sluit()
    return list(uit.values())


def hoofdstukken(index: str, titel: str) -> list[tuple[str, str]]:
    """(pad, kop) per hoofdstuk van een titel uit de index, zonder vervallen en gereserveerde hoofdstukken."""
    uit = []
    for pad, kop in re.findall(rf'(?is)<a[^>]+href="({titel}/T\d+_Ch\w+\.html?)"[^>]*>(.*?)</a>', index):
        kop = " ".join(html.unescape(re.sub(r"<[^>]+>", "", kop)).replace("\xa0", " ").split())
        if not re.search(r"REPEALED|RESERVED", kop, re.I):
            uit.append((pad, kop.split(" (§")[0]))
    return uit


def parse(wet_id: str, paginas: list[tuple[str, bytes]], titel: str | None = None) -> Geparseerd:
    """`paginas`: (kop, inhoud) per opgehaalde pagina."""
    artikelen: list[Artikel] = []
    for kop, data in paginas:
        pagina = data.decode("cp1252", "replace")
        artikelen += grondwet(pagina) if wet_id == "constitution" else hoofdstuk(pagina, kop)
    if not artikelen:
        raise ValueError(f"fsmlaw.org: geen artikelen in {wet_id}")
    bron = BASIS + ("constitution/constitution.htm" if wet_id == "constitution" else "code/indexcode2014.html")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=VERSIE, bron_url=bron, artikelen=artikelen,
                      ruw=b"\n".join(d for _, d in paginas), ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        def haal(url: str):
            r = c.get(url)
            r.raise_for_status()
            return r

        if wet_id == "constitution":
            return parse(wet_id, [("", haal(BASIS + "constitution/constitution.htm").content)], titel)
        index = haal(BASIS + "code/indexcode2014.html").content.decode("cp1252", "replace")
        paginas = []
        for pad, kop in hoofdstukken(index, wet_id):
            r = c.get(f"{BASIS}code/{pad}")
            if r.status_code == 404:  # de index linkt ook naar bijlagen die er niet zijn
                continue
            r.raise_for_status()
            paginas.append((kop, r.content))
    return parse(wet_id, paginas, titel)
