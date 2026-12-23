"""AM: ARLIS (arlis.am), de officiële juridische databank van Armenië, als HTML.

`https://www.arlis.am/hy/acts/{id}` geeft de hele geldende tekst in één pagina (Armeens). Een artikelkop is een
tabelrij (`Հոդված 3.` en het opschrift), de leden zijn alinea's eronder. Koppen: `… ԲԱԺԻՆ` (deel), `Գ Լ ՈՒ Խ N`
(hoofdstuk) en `§ N.`, met hun titel op de regels erna.

De Grondwet (akte 102510) staat in de wijzigingswet van 2015: eerst art. 1 van die wet, dan de Grondwet vanaf
art. 1, na `»:` art. 2 van de wet. Begint de nummering opnieuw bij 1, dan vervalt wat ervoor stond; een tweede
art. 2 sluit af. Er is geen robots.txt (404, 23-12-2026). Een peildatum geeft de pagina niet machineleesbaar: de versie is de
dag van ophalen.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.arlis.am/hy/acts/"
GRONDWET = "102510"
_BLOK = re.compile(r"(?is)<tr\b[^>]*>.*?</tr>|<p\b[^>]*>(?:(?!<table).)*?</p>")
_ARTIKEL = re.compile(r"^Հոդված\s*(\d+(?:\s*\.+\d+)*)\s*\.?\s*(.*)$", re.S)
_DEEL = re.compile(r"^\S.*ԲԱԺԻՆ$")
_HOOFDSTUK = re.compile(r"^Գ\s?Լ\s?ՈՒ\s?Խ\s*[\d.]+")
_PARAGRAAF = re.compile(r"^§\s*[\d.]+")
_SLOT = re.compile(r"^Հայաստանի Հանրապետության\s*Նախագահ")  # ondertekening


def _boven(m: re.Match) -> str:
    inhoud = re.sub(r"<[^>]+>|&nbsp;|\s", "", m.group(1))
    return f".{inhoud}" if inhoud.isdigit() else m.group(1)


def _schoon(fragment: str) -> str:
    t = re.sub(r"(?is)<sup\b[^>]*>(.*?)</sup>", _boven, fragment)  # art. 204¹ is "204.1", niet "2041"
    t = re.sub(r"(?i)<br\s*/?>|</td>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")).strip()


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", "replace")
    blokken: list[list] = []  # [nummer, opschrift, alinea's, pad]
    pad: dict[int, str] = {}
    titel_van: int | None = None  # niveau van de kop waarvan de titel nog volgt
    huidig: list | None = None
    for m in _BLOK.finditer(pagina):
        rij = m.group(0)[:3].lower() == "<tr"
        regel = _schoon(m.group(0))
        if not regel:
            continue
        niveau = 0 if _DEEL.match(regel) else 1 if _HOOFDSTUK.match(regel) else 2 if _PARAGRAAF.match(regel) else None
        if niveau is not None:
            pad = {k: v for k, v in pad.items() if k < niveau} | {niveau: regel}
            titel_van, huidig = niveau, None
            continue
        if a := _ARTIKEL.match(regel):
            nummer, rest = re.sub(r"\.+", ".", re.sub(r"\s", "", a.group(1))), a.group(2).strip()  # ook "267.¹"
            if nummer == "2" and len(blokken) > 2:
                break  # art. 2 van de wijzigingswet, achter de Grondwet
            if nummer == "1":
                blokken = []  # de nummering begint (opnieuw): wat ervoor stond, hoort bij de wijzigingswet
            huidig = [nummer, rest if rij else "", [] if rij or not rest else [rest], " › ".join(pad[k] for k in sorted(pad))]
            blokken.append(huidig)
            titel_van = None
            continue
        if titel_van is not None:
            pad[titel_van] = f"{pad[titel_van]} {regel}"
            continue
        if blokken and _SLOT.match(regel):
            break
        if huidig is not None:
            huidig[2].append(regel)
    if wet_id == GRONDWET and blokken and blokken[-1][2]:  # het slothaakje van het citaat in de wijzigingswet
        blokken[-1][2][-1] = re.sub(r"»[:։]$", "", blokken[-1][2][-1])
    artikelen = [Artikel(nummer=n, tekst="\n\n".join(t) or kop or "—", opschrift=kop or None if t else None, pad=p or None)
                 for n, kop, t, p in blokken]
    if titel is None:
        t = re.search(r"(?is)<title>(.*?)</title>", pagina)
        titel = _schoon(t.group(1)) if t else wet_id
    return Geparseerd(wet_id=wet_id, titel=titel, versie=date.today().isoformat(), bron_url=bron_url or BASIS + wet_id,
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(BASIS + wet_id)
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel)
