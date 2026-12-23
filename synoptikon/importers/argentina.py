"""AR: Argentina.gob.ar, sección Normativa (de InfoLEG-teksten), HTML.

De gebruiksvoorwaarden van argentina.gob.ar geven alle inhoud vrij onder CC BY 4.0, tenzij anders vermeld
(https://www.argentina.gob.ar/terminos-y-condiciones, gelezen 23-12-2026). robots.txt vraagt Crawl-delay 10
(`http.py`). `/normativa/nacional/{slug}/actualizacion` is de bijgewerkte tekst; `…/texto` de oorspronkelijke
(voor de Grondwet is dat de officieel geordende tekst, ley 24430).

`wet_id` is "{slug}/{actualizacion|texto}". De tekst staat in `div.infoleg-norma-body`; `<details>` bevat alleen
errata, bijlagen en wijzigingsgeschiedenis. Van ley 26994 is alleen Anexo I het wetboek. Een peildatum staat niet
machineleesbaar op de pagina: de versie is de dag van ophalen.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.argentina.gob.ar/normativa/nacional/"
GRONDWET = "ley-24430-804/texto"
CODIGO = "ley-26994-235975/actualizacion"
_ARTIKEL = re.compile(r"(?i)^(?:art[íi]culo|art\.)\s*(\d+)\s*[°º]?\s*(bis|ter|qu[aá]ter|quinquies)?\s*[°º]?\s*[.,:—–-]+[\s—–-]*(.*)$")
_KOPPEN = (r"libro|primera parte|segunda parte|parte", r"t[íi]tulo", r"cap[íi]tulo", r"secci[óo]n", r"par[áa]grafo")
_KOP = re.compile(r"(?i)^(?:" + "|".join(f"({k})" for k in _KOPPEN) + r")(?!\w)")
_EINDE = re.compile(r"(?i)^(?:dada en la sala|disposiciones transitorias|anexo ii\b)")


def _regels(tekst: str) -> list[str]:
    begin = tekst.find('class="infoleg-norma-body')
    if begin < 0:
        raise ValueError("argentina.gob.ar: geen wettekst op de pagina")
    body = tekst[tekst.find(">", begin) + 1:tekst.find("</article>", begin)]
    body = re.sub(r"(?is)<!--.*?-->|<(details|script|style|table)\b.*?</\1>", "", body)
    body = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h\d>|<p\b[^>]*>", "\n", body)
    plat = html.unescape(re.sub(r"<[^>]+>", "", body))
    plat = re.sub(r"\) +(?=ARTICULO \d+\.-)", ")\n", plat)  # CCyC art. 1199 staat achter de noot van art. 1198
    return [r for r in (re.sub(r"\s+", " ", x).strip() for x in plat.split("\n")) if r]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    regels = _regels(data.decode("utf-8", "replace"))
    if wet_id == CODIGO:  # ley 26994 zelf en Anexo II horen niet bij het wetboek
        regels = regels[next(i for i, r in enumerate(regels) if r == "ANEXO I") + 1:]
    elif wet_id == GRONDWET:  # de vier artikelen van ley 24430 gaan aan de Grondwet vooraf
        regels = regels[max(i for i, r in enumerate(regels) if r.upper().startswith("CONSTITUCION DE LA NACION")) + 1:]
    blokken: list[list] = []  # [nummer, alinea's, pad]
    pad: dict[int, str] = {}
    huidig: list | None = None
    open_kop: int | None = None  # kopregel waarvan de naam op de volgende regel staat
    for regel in regels:
        if _EINDE.match(regel):
            if huidig is not None or blokken:
                break
        if a := _ARTIKEL.match(regel):
            nummer = a.group(1) + (f" {a.group(2).lower().replace('á', 'a')}" if a.group(2) else "")
            huidig = [nummer, [a.group(3)] if a.group(3) else [], " › ".join(pad[k] for k in sorted(pad))]
            blokken.append(huidig)
            open_kop = None
        elif open_kop is not None and re.fullmatch(r"(?i)parte (general|especial)", regel):  # naam van het Libro
            pad[open_kop] += f": {regel}"
            open_kop = None
        elif (k := _KOP.match(regel)) and len(regel) < 120 and not regel.endswith((".", ";", ":", ",")):
            open_kop = k.lastindex - 1
            pad = {n: v for n, v in pad.items() if n < open_kop} | {open_kop: regel}
            huidig = None
        elif open_kop is not None and len(regel) < 200:
            pad[open_kop] += f": {regel}"
            open_kop = None
        elif huidig is not None:
            huidig[1].append(regel)
    artikelen = [Artikel(nummer=n, tekst="\n\n".join(t) or "—", pad=p or None) for n, t, p in blokken]
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=date.today().isoformat(),
                      bron_url=bron_url or BASIS + wet_id, artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(BASIS + wet_id)
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel)
