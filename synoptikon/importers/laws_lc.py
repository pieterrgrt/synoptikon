"""LC: Revised Laws of Saint Lucia (2023), attorneygeneralchambers.com, één HTML-pagina per onderdeel.

`/laws-of-saint-lucia/<wet>` geeft de inhoudsopgave; elk onderdeel staat in `<section id="document">` met een kop
(`<h3>`) en alinea's. Twee vormen, ook door elkaar in het Civil Code: de kop is het artikel zelf (`5.   Opschrift`),
of de kop is een hoofdstuk en de artikelen beginnen in een alinea met `24.`. Bijlagen (`schedule…`) en uitvoerings-
regelingen (na de kop SUBSIDIARY LEGISLATION) vallen weg. robots.txt (23-12-2026) verbiedt alleen /wp-admin/.
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://attorneygeneralchambers.com/laws-of-saint-lucia/"
VERSIE = "2023-12-31"  # "Showing the law as at 31 December 2023"
_DOC = re.compile(r'<section id="document">(.*?)</section>', re.S)
_H3 = re.compile(r"<h3>(.*?)</h3>", re.S)
_P = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S)
_NUMMER = re.compile(r"^(\d{1,4})([A-Z]{0,2})\.(?!\d)\s*(.*)$")


def _schoon(stuk: str) -> str:
    stuk = re.sub(r"<br\s*/?>", " ", stuk)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", stuk)).replace("\xa0", " ").split())


def onderdelen(pagina: str, slug: str) -> list[str]:
    """De paden van de onderdelen uit de inhoudsopgave, in volgorde, zonder bijlagen en uitvoeringsregelingen."""
    eind = pagina.rfind("/subsidiary-legislation\"")
    paden = re.findall(r'href="(?:https?://attorneygeneralchambers\.com)?/laws-of-saint-lucia/' + re.escape(slug)
                       + r'/([^"#?]+)"', pagina[:eind] if eind > 0 else pagina)
    return [p for p in dict.fromkeys(paden) if p not in ("act", "subsidiary-legislation") and "schedule" not in p]


def artikelen(paginas: list[str]) -> list[Artikel]:
    uit: list[tuple[str, str | None, str | None, list[str]]] = []
    vorige = 0
    pad = None
    for pagina in paginas:
        doc = _DOC.search(pagina)
        if not doc:
            continue
        h = _H3.search(doc.group(1))
        kop = _schoon(h.group(1)) if h else ""
        k = _NUMMER.match(kop)
        huidig = None
        if k and int(k.group(1)) >= vorige:
            vorige = int(k.group(1))
            huidig = []
            uit.append((k.group(1) + k.group(2), k.group(3) or None, pad, huidig))
        elif kop:
            pad = kop
        sectie = huidig is not None  # de kop was het artikel: nummers in de tekst zijn dan opsommingen
        for p in _P.finditer(doc.group(1)):
            regel = _schoon(p.group(1))
            if not regel:
                continue
            a = None if sectie else _NUMMER.match(regel)
            if a and (not uit or vorige <= int(a.group(1)) <= vorige + 300):
                vorige = int(a.group(1))
                huidig = [a.group(3)] if a.group(3) else []
                uit.append((a.group(1) + a.group(2), None, pad, huidig))
            elif huidig is not None:
                huidig.append(regel)
    return [Artikel(nummer=n, tekst="\n\n".join(t), opschrift=o, pad=p) for n, o, p, t in uit if t]


def parse(paginas: list[str], wet_id: str, titel: str | None = None) -> Geparseerd:
    lijst = artikelen(paginas)
    if not lijst:
        raise ValueError(f"Saint Lucia: geen artikelen in {wet_id}")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=VERSIE, bron_url=BASIS + wet_id, artikelen=lijst,
                      ruw="\n".join(m.group(0) for p in paginas if (m := _DOC.search(p))).encode(), ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(BASIS + wet_id)
        r.raise_for_status()
        paden = onderdelen(r.text, wet_id)
        paginas = []
        for pad in paden:
            r = c.get(f"{BASIS}{wet_id}/{pad}")
            r.raise_for_status()
            paginas.append(r.text)
    return parse(paginas, wet_id, titel)
