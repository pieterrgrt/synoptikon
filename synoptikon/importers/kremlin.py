"""RU: kremlin.ru (Банк документов), HTML. Alle materialen staan onder CC BY 4.0 (voettekst van de site).

`http://kremlin.ru/acts/bank/{id}` en `…/page/{n}` geven een wet in stukken van 20.000 tekens ruwe HTML; de
stukken knippen midden in een woord en de site sluit en heropent daar de tag, dus `plak` haalt die toegevoegde
tags weg vóór het ontleden. De Grondwet staat in één
pagina op `/acts/constitution/item`. robots.txt (23-12-2026) sluit alleen zoeken, abonnementen en kopieerroutes uit.

Een artikel begint met `Статья N.` (in de Grondwet een eigen kop `<h3>`); koppen: `Раздел`, `Подраздел`, `Глава`, `§`.
Superscripts zijn onderverdelingen (art. 67¹ is "67.1"), sterretjes zijn voetnoten. In de Банк документов is het
superscript in de tekst verdwenen: art. 8¹ staat er als "81" tussen art. 8 en 9 (`_onderverdeling` herkent dat). Een peildatum geeft de pagina
niet machineleesbaar: de versie is de dag van ophalen.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "http://kremlin.ru/acts/bank/"
GRONDWET_ID = "constitution"
GRONDWET = "http://kremlin.ru/acts/constitution/item"
_STUK = re.compile(r'(?s)reader_act_body"><div>(.*?)</div></div>')
_PAGINAS = re.compile(r'data-pages="(\d+)"')
_BLOK = re.compile(r"(?s)<(h[1-6]|p)\b[^>]*>(.*?)</\1>")
_ARTIKEL = re.compile(r"^Статья\s+(\d+(?:\.\d+)*(?:-\d+)?)\s*\.?\s*(.*)$", re.S)
# Na "Раздел" enz. hoort een nummer: "Раздел имущества…" (art. 1050) is een gewone alinea.
_RANG = r"(?:\d|[IVXІХ]+(?![а-яё])|(?i:перв|втор|трет|четв|пят)[а-яё]+\b)"
_KOP = re.compile(r"^(?:(?:(РАЗДЕЛ|Раздел)|(ПОДРАЗДЕЛ|Подраздел)|(ГЛАВА|Глава))\s*" + _RANG + r"|(§)\s*\S)")


# Tussenkopje binnen een paragraaf: "8. Производственные кооперативы". Een lid eindigt op een leesteken of op ")".
_SUBKOP = re.compile(r"^\d+(?:\.\d+)*\.\s+(?:.*[^.;:,)\s]|\(Стать[^)]*\))$")
_SUBNOOT = re.compile(r"^\(.*[Пп]одпараграф.*\)$")
_NAAD_VOOR = re.compile(r"^\s*<(?:p|h\d)\b[^>]*>")
_NAAD_NA = re.compile(r"</(?:p|h\d)>\s*$")
_SLOT = re.compile(r"^Президент Российской Федерации\s+[А-ЯЁ]\.\s?[А-ЯЁ][а-яё]+$")


def _schoon(fragment: str) -> str:
    t = re.sub(r"(?s)<sup\b[^>]*>(.*?)</sup>", _boven, fragment)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")).strip()


def _boven(m: re.Match) -> str:
    cijfers = re.sub(r"<[^>]+>|\D", "", m.group(1))
    return f".{cijfers}" if cijfers else ""


_SPRONG = 60  # zo veel artikelen verder dan het vorige is geen gewoon nummer meer


def _onderverdeling(nummer: str, vorige: int) -> str:
    """"81" na art. 8 is art. 8.1, "12316" na art. 123.15 is art. 123.16, "1061" na art. 65 is art. 106.1;
    "9" na art. 8 blijft 9."""
    kaal, streep, rest = nummer.partition("-")
    if not vorige or "." in kaal or int(kaal) == vorige + 1:
        return nummer
    stam = str(vorige)
    if not (len(kaal) > len(stam) and kaal.startswith(stam)):
        if int(kaal) <= vorige + _SPRONG:
            return nummer
        stam = next((kaal[:i] for i in range(1, len(kaal)) if vorige <= int(kaal[:i]) <= vorige + _SPRONG), None)
        if stam is None:
            return nummer
    return f"{stam}.{kaal[len(stam):]}{streep}{rest}"


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    """`data`: de pagina van de Grondwet, of de aan elkaar geplakte stukken van een wet."""
    tekst = data.decode("utf-8", "replace")
    if wet_id == GRONDWET_ID:
        begin = tekst.find('itemprop="articleBody"')
        eind = tekst.find("</article>", max(begin, 0))
        tekst = tekst[max(begin, 0):eind if eind > 0 else len(tekst)]
    blokken: list[list] = []  # [nummer, opschrift, alinea's, pad]
    pad: dict[int, str] = {}
    huidig: list | None = None
    vorige = 0  # hoofdnummer van het vorige artikel
    for m in _BLOK.finditer(tekst):
        regel = _schoon(m.group(2))
        if not regel:
            continue
        if a := _ARTIKEL.match(regel):
            nummer = _onderverdeling(a.group(1), vorige)
            vorige = int(re.match(r"\d+", nummer).group())
            huidig = [nummer, a.group(2).strip(), [], " › ".join(pad[k] for k in sorted(pad))]
            blokken.append(huidig)
        elif _SUBNOOT.match(regel):
            continue
        elif _SUBKOP.match(regel) and len(regel) < 200:
            pad = {n: v for n, v in pad.items() if n < 4} | {4: regel}
            huidig = None
        elif _SLOT.match(regel):  # ondertekening, niet een lid dat met "Президент" begint
            huidig = None
        elif (k := _KOP.match(regel)) and len(regel) < 250:
            niveau = k.lastindex - 1
            pad = {n: v for n, v in pad.items() if n < niveau} | {niveau: regel}
            huidig = None
        elif m.group(1) != "p":  # een andere kop (bijv. de overgangsbepalingen): daar hoort geen artikel meer bij
            huidig = None
        elif huidig is not None:
            huidig[2].append(regel)
    artikelen = [Artikel(nummer=n, tekst="\n\n".join(t) or kop or "—", opschrift=(kop or None) if t else None, pad=p or None)
                 for n, kop, t, p in blokken]
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=date.today().isoformat(),
                      bron_url=bron_url or (GRONDWET if wet_id == GRONDWET_ID else BASIS + wet_id),
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def plak(stukken: list[str]) -> str:
    """Stukken aan elkaar, zonder de tag die de site aan het eind van het ene en het begin van het volgende toevoegt."""
    uit = list(stukken)
    for i in range(len(uit) - 1):
        uit[i] = _NAAD_NA.sub("", uit[i])
        uit[i + 1] = _NAAD_VOOR.sub("", uit[i + 1])
    return "".join(uit)


def _stuk(pagina: str) -> str:
    m = _STUK.search(pagina)
    if m is None:
        raise ValueError("kremlin.ru: geen wettekst op de pagina")
    return m.group(1)


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """`wet_id`: nummer in de Банк документов (7279) of 'constitution'."""
    with client(timeout=120.0) as c:
        def pagina(url: str) -> str:
            r = c.get(url)
            r.raise_for_status()
            return r.text

        if wet_id == GRONDWET_ID:
            return parse(pagina(GRONDWET).encode(), wet_id, titel=titel)
        eerste = pagina(BASIS + wet_id)
        aantal = int(m.group(1)) if (m := _PAGINAS.search(eerste)) else 1
        stukken = [_stuk(eerste)] + [_stuk(pagina(f"{BASIS}{wet_id}/page/{n}")) for n in range(2, aantal + 1)]
    return parse(plak(stukken).encode(), wet_id, titel=titel)
