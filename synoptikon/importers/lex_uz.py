"""UZ: lex.uz (Nationale database van wetgeving van Oezbekistan), de Konstitutsiya als HTML.

`https://lex.uz/docs/{id}` geeft de tekst van een document in één pagina (Oezbeeks, Cyrillisch schrift). Elk
element staat in `<div class="KLASSE lx_elem"><div class="lx_elem2">…knoppen…</div><div name="N" id="N">TEKST</div></div>`.
Klassen: `ACT_TITLE` (titel), `TEXT_HEADER_DEFAULT` (kop van een deel `… БЎЛИМ. …` of hoofdstuk `… боб. …`),
`CLAUSE_DEFAULT` (`N-модда.`, het begin van een artikel) en `ACT_TEXT` (alinea). De preambule staat vóór het
eerste artikel en valt weg; opmerkingenblokken (`TEXT_CENTER`, `COMMENTLEXUZ`) hebben geen `lx_elem` en blijven
buiten beeld. robots.txt (22-12-2026) geeft een 302 naar een 404-pagina: er zijn geen beperkingen opgegeven.

Document 6445145 is de Konstitutsiya van 2023 (referendum van 30 april 2023); de versiedatum komt uit de
`<title>` (`30.04.2023.`), ontbreekt die, dan de datum van vandaag.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://lex.uz/docs/"
_ELEM = re.compile(r'<div class="(\w+) lx_elem"[^>]*><div class="lx_elem2">.*?</div></div>'
                   r'<div name="\d+" id="\d+">(.*?)</div></div>', re.S)
_ARTIKEL = re.compile(r"^(\d+(?:-\d+)?)\s*-\s*модда\.?$", re.I)
_DEEL = re.compile(r"\bБЎЛИМ\b", re.I)
_TITEL = re.compile(r"<title>(.*?)</title>", re.S | re.I)
_DATUM = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")


def _schoon(inner: str) -> str:
    inner = re.sub(r"<br\s*/?>", " ", inner, flags=re.I)
    tekst = html.unescape(re.sub(r"<[^>]+>", " ", inner))
    return re.sub(r"\s+", " ", tekst.replace("\xa0", " ")).strip()


def _versie(pagina: str) -> str:
    m = _TITEL.search(pagina)
    d = _DATUM.search(html.unescape(m.group(1)).replace("\xa0", " ")) if m else None
    return f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else date.today().isoformat()


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    artikelen: list[Artikel] = []
    deel = hoofdstuk = nummer = pad = None
    alineas: list[str] = []
    gevonden_titel = None

    def sluit() -> None:
        nonlocal nummer, pad, alineas
        if nummer is not None and alineas:
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas), pad=pad))
        nummer = pad = None
        alineas = []

    for m in _ELEM.finditer(pagina):
        klasse, tekst = m.group(1), _schoon(m.group(2))
        if not tekst:
            continue
        if klasse == "ACT_TITLE":
            gevonden_titel = gevonden_titel or tekst
        elif klasse == "TEXT_HEADER_DEFAULT":
            sluit()
            if _DEEL.search(tekst):
                deel, hoofdstuk = tekst, None
            else:
                hoofdstuk = tekst
        elif klasse == "CLAUSE_DEFAULT":
            sluit()
            a = _ARTIKEL.match(tekst)
            if a:
                nummer = a.group(1)
                pad = " › ".join(d for d in (deel, hoofdstuk) if d) or None
        elif klasse == "ACT_TEXT" and nummer is not None:
            alineas.append(tekst)
    sluit()
    titel = titel or (gevonden_titel or "Ўзбекистон Республикаси Конституцияси").title()
    return Geparseerd(wet_id=wet_id, titel=titel, versie=_versie(pagina), bron_url=bron_url or BASIS + wet_id,
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = BASIS + wet_id
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
