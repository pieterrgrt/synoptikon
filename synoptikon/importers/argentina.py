"""AR: Argentina.gob.ar, sección Normativa (de InfoLEG-teksten), HTML.

De gebruiksvoorwaarden van argentina.gob.ar geven alle inhoud vrij onder CC BY 4.0, tenzij anders vermeld
(https://www.argentina.gob.ar/terminos-y-condiciones, gelezen 23-12-2026). robots.txt vraagt Crawl-delay 10
(`http.py`). `/normativa/nacional/{slug}/actualizacion` is de bijgewerkte tekst; `…/texto` de oorspronkelijke
(voor de Grondwet is dat de officieel geordende tekst, ley 24430).

`wet_id` is "{slug}/{actualizacion|texto}". De tekst staat in `div.infoleg-norma-body`; `<details>` bevat alleen
errata, bijlagen en wijzigingsgeschiedenis. Van ley 26994 is alleen Anexo I het wetboek.

In de leyes 19.550 en 17.454 staat vóór elk artikel een kopje op een eigen regel ("Concepto.", "INDELEGABILIDAD"); dat
wordt het opschrift van het artikel (`_KOPJE`). Van de Grondwet komen de preambule ("Preámbulo") en de
overgangsbepalingen ("transitoria 1" … "transitoria 17") mee als eigen eenheden. Een peildatum staat niet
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
VENNOOTSCHAPPEN = "ley-19550-25553/actualizacion"
PROCESRECHT = "ley-17454-16547/actualizacion"
_ARTIKEL = re.compile(r"(?i)^(?:art[íi]culo|art\.?)\s*(\d+)\s*[°º]?\s*(bis|ter|qu[aá]ter|quinquies|quinter)?\s*[°º]?\s*[.,:—–-]+[\s—–-]*(.*)$")
_KOPPEN = (r"libro|primera parte|segunda parte|parte", r"t[íi]tulo", r"cap[íi]tulo", r"secci[óo]n", r"par[áa]grafo")
_KOP = re.compile(r"(?i)^(?!libro de\b)(?:" + "|".join(f"({k})" for k in _KOPPEN) + r")(?!\w)")
_EINDE = re.compile(r"(?i)^(?:dada en la sala|disposiciones transitorias|anexo ii\b)")


def _los(regel: str, lengte: int) -> bool:
    """Een korte regel die met een hoofdletter begint en geen zin of opsomming afsluit."""
    return len(regel) < lengte and regel[0].isupper() and not regel.endswith((";", ":", ",", ")")) \
        and not re.match(r"\w\)", regel)


# Per wet: is de regel vlak vóór een artikel een kopje?
_KOPJE = {
    VENNOOTSCHAPPEN: lambda r: _los(r, 150),
    PROCESRECHT: lambda r: len(r) < 150 and (r.isupper() or (_los(r, 150) and not r.endswith("."))),
    CODIGO: lambda r: _los(r, 50) and not r.endswith("."),  # "debe establecer un plazo de duración" is tekst
}
_RANGTELWOORDEN = ("primera segunda tercera cuarta quinta sexta septima octava novena decima undecim duodecima "
                   "decimotercera decimocuarta decimoquinta decimosexta decimoseptima").split()
_TRANSITORIA = re.compile(r"^([A-Za-zéÉ]+)\.\s+(.*)$")


def _overgang(regels: list[str]) -> list[Artikel]:
    """De overgangsbepalingen van de Grondwet, genummerd in woorden ("Primera.", "Undécimo.")."""
    uit: list[tuple[int, list[str]]] = []
    for regel in regels:
        if regel.upper().startswith("DADA EN LA SALA"):
            break
        m = _TRANSITORIA.match(regel)
        woord = m.group(1).lower().replace("é", "e") if m else ""
        nummer = next((n for n, w in enumerate(_RANGTELWOORDEN, 1) if woord[:-1] == w[:len(woord) - 1] and len(woord) >= len(w)), None)
        if nummer == len(uit) + 1:
            uit.append((nummer, [m.group(2)]))
        elif uit:
            uit[-1][1].append(regel)
    return [Artikel(nummer=f"transitoria {n}", tekst="\n\n".join(t), pad="Disposiciones transitorias") for n, t in uit]


def _regels(tekst: str) -> list[str]:
    begin = tekst.find('class="infoleg-norma-body')
    if begin < 0:
        raise ValueError("argentina.gob.ar: geen wettekst op de pagina")
    body = tekst[tekst.find(">", begin) + 1:tekst.find("</article>", begin)]
    body = re.sub(r"(?is)<!--.*?-->|<(details|script|style|table)\b.*?</\1>", "", body)
    body = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</h\d>|<p\b[^>]*>", "\n", body)
    plat = html.unescape(re.sub(r"<[^>]+>", "", body))
    plat = re.sub(r"(?m)^\s*>(?=CAPITULO|TITULO|SECCION)", "", plat)  # losse ">" in het CCyC
    plat = re.sub(r"\) +(?=ARTICULO \d+\.-)", ")\n", plat)  # CCyC art. 1199 staat achter de noot van art. 1198
    return [r for r in (re.sub(r"\s+", " ", x).strip() for x in plat.split("\n")) if r]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    regels = _regels(data.decode("utf-8", "replace"))
    if wet_id == CODIGO:  # ley 26994 zelf en Anexo II horen niet bij het wetboek
        regels = regels[next(i for i, r in enumerate(regels) if r == "ANEXO I") + 1:]
    voor: list[Artikel] = []
    na: list[Artikel] = []
    if wet_id == GRONDWET:  # de vier artikelen van ley 24430 gaan aan de Grondwet vooraf
        regels = regels[max(i for i, r in enumerate(regels) if r.upper().startswith("CONSTITUCION DE LA NACION")) + 1:]
        if regels[0].upper() in ("PREÁMBULO", "PREAMBULO"):
            voor = [Artikel(nummer="Preámbulo", tekst=regels[1])]
            regels = regels[2:]
        start = next((i for i, r in enumerate(regels) if r.upper() == "DISPOSICIONES TRANSITORIAS"), None)
        if start is not None:
            na = _overgang(regels[start + 1:])
    blokken: list[list] = []  # [nummer, alinea's, pad]
    pad: dict[int, str] = {}
    huidig: list | None = None
    open_kop: int | None = None  # kopregel waarvan de naam op de volgende regel staat
    kopje = _KOPJE.get(wet_id)
    opschrift: str | None = None  # kopje dat bij het volgende artikel hoort
    for i, regel in enumerate(regels):
        if (kopje and open_kop is None and not _ARTIKEL.match(regel) and not _KOP.match(regel) and not _EINDE.match(regel)
                and (huidig is None or huidig[1] or opschrift) and kopje(regel)):
            volgt = regels[i + 1:i + 3]
            # In het procesrecht staan soms twee kopjes in hoofdletters boven elkaar.
            dubbel = (wet_id == PROCESRECHT and regel.isupper() and len(volgt) == 2 and volgt[0].isupper()
                      and not _KOP.match(volgt[0]) and _ARTIKEL.match(volgt[1]))
            if dubbel or (volgt and _ARTIKEL.match(volgt[0])):
                opschrift = f"{opschrift} · {regel}" if opschrift else regel
                continue
        if _EINDE.match(regel):
            if huidig is not None or blokken:
                break
        if a := _ARTIKEL.match(regel):
            nummer = a.group(1) + (f" {a.group(2).lower().replace('á', 'a')}" if a.group(2) else "")
            huidig = [nummer, [a.group(3)] if a.group(3) else [], " › ".join(pad[k] for k in sorted(pad)), opschrift]
            opschrift = None
            blokken.append(huidig)
            open_kop = None
        elif open_kop is not None and re.fullmatch(r"(?i)parte (general|especial)", regel):  # naam van het Libro
            pad[open_kop] += f": {regel}"
            open_kop = None
        elif (k := _KOP.match(regel)) and len(regel) < 120 and not regel.endswith((";", ":", ",")) and (
                not regel.endswith(".") or (wet_id == PROCESRECHT and re.match(r"SECCION \d", regel))):
            niveau = k.lastindex - 1
            pad = {n: v for n, v in pad.items() if n < niveau} | {niveau: regel}
            # "CAPITULO I - COMPETENCIA" (procesrecht) heeft zijn naam al
            open_kop = None if wet_id == PROCESRECHT and " - " in regel else niveau
            huidig = None
        elif wet_id == VENNOOTSCHAPPEN and len(regel) < 80 and re.match(r"\d+º\.\s+Del?\b", regel):  # "2º. Del capital …"
            pad = {n: v for n, v in pad.items() if n < 5} | {5: regel}
            huidig = None
        elif open_kop is not None and len(regel) < 200:
            pad[open_kop] += f": {regel}"
            open_kop = None
        elif huidig is not None:
            huidig[1].append(regel)
    artikelen = voor + [Artikel(nummer=n, tekst="\n\n".join(t) or "—", pad=p or None, opschrift=o[:300] if o else None)
                        for n, t, p, o in blokken] + na
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=date.today().isoformat(),
                      bron_url=bron_url or BASIS + wet_id, artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(BASIS + wet_id)
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel)
