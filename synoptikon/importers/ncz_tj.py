"""TJ: ncz.tj (Nationaal centrum voor wetgeving bij de president van Tadzjikistan), wetten als HTML in het Russisch.

`https://ncz.tj/content/<titel>` geeft een hele wet in één Drupal-pagina (`field-name-body`): elke alinea is een
`<div>` of `<p>`, koppen zijn `РАЗДЕЛ`, `ПОДРАЗДЕЛ`, `ГЛАВА`/`Глава` en `§`, artikelen beginnen met `Статья N`
(ingevoegde artikelen: `Статья 64(1)`, hier `64-1`). Het Burgerlijk Wetboek begint met een inhoudsopgave; die
artikelen hebben geen tekst en vallen vanzelf weg. robots.txt (23-12-2026): `Crawl-delay: 10`, /content/ mag.
"""
from __future__ import annotations

import html
import re
from datetime import date
from urllib.parse import quote

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://ncz.tj/content/"
# korte sleutel → titel van de pagina
PAGINAS = {
    "konstitutsiya": "конституция-республики-таджикистан",
    "gk": "гражданский-кодекс-республики-таджикистан",
    "gpk": "гражданский-процессуальный-кодекс-республики-таджикистан",
    "epk": "экономический-процессуальный-кодекс-республики-таджикистан",
    "tk": "трудовой-кодекс-республики-таджикистан",
    "sk": "семейный-кодекс-республики-таджикистан",
    "potreb": "закон-республики-таджикистан-о-защите-прав-потребителей",
    "ao": "закон-республики-таджикистан-об-акционерных-обществах",
}

_BLOK = re.compile(r"</p>|<br\s*/?>|</h\d>|</div>|</li>", re.I)
_ARTIKEL = re.compile(r"^Статья\s*(\d+(?:\.\d+)?)\s*(?:\((\d+)\))?\s*\.?\s*(.*)$")
_KOP = re.compile(r"^(ЧАСТЬ|РАЗДЕЛ|ПОДРАЗДЕЛ|ГЛАВА|Глава|§)\s*\S")
_NIVEAU = ("ЧАСТЬ", "РАЗДЕЛ", "ПОДРАЗДЕЛ", "ГЛАВА", "§")
# taalschakelaar, overgangsbepalingen of het begeleidende besluit: hierna geen wettekst meer
_EINDE = re.compile(r"^(ПЕРЕХОДНЫЕ ПОЛОЖЕНИЯ|English( Тоҷикӣ)?|Тоҷикӣ|ЗАКОН РЕСПУБЛИКИ ТАДЖИКИСТАН|Маджлиси Оли .*постановляет:?)$")
_MAANDEN = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября",
            "ноября", "декабря")
_DATUM = re.compile(r"\b(\d{1,2})(?:\.\s?(\d{2})\.\s?|\s+(" + "|".join(_MAANDEN) + r")\s+)((?:19|20)\d{2})")


def _datums(regel: str) -> list[str]:
    return [f"{j}-{int(m) if m else _MAANDEN.index(woord) + 1:02d}-{int(d):02d}" for d, m, woord, j in _DATUM.findall(regel)]


def _regels(pagina: str) -> list[str]:
    begin = pagina.find("field-name-body")
    if begin < 0:
        raise ValueError("ncz.tj: geen wettekst op de pagina")
    begin = pagina.index(">", begin) + 1
    eind = pagina.find("</article>", begin)
    stuk = pagina[begin:eind if eind > 0 else None]
    regels = []
    for blok in _BLOK.split(stuk):
        kaal = html.unescape(re.sub(r"<[^>]+>", "", blok.replace("\n", " "))).replace("\xa0", " ").replace("\u200b", "")
        kaal = " ".join(kaal.split())
        if kaal:
            regels.append(kaal)
    return regels


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", "replace")
    artikelen: list[Artikel] = []
    niveaus: dict[str, str] = {}
    nummer = opschrift = pad = open_kop = None
    alineas: list[str] = []
    datums: list[str] = []
    jaren: list[str] = []

    def sluit() -> None:
        nonlocal nummer, alineas
        if nummer is not None and alineas:
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas), opschrift=opschrift, pad=pad))
        nummer = None
        alineas = []

    regels = _regels(pagina)
    for i, regel in enumerate(regels):
        ondertekening = regel == "Президент" and "Рахмон" in " ".join(regels[i + 1:i + 2])
        if artikelen and (ondertekening or _EINDE.match(regel)):
            break
        a = _ARTIKEL.match(regel)
        if a:
            sluit()
            open_kop = None
            nummer = a.group(1) + (f"-{a.group(2)}" if a.group(2) else "")
            if nummer == "1" and len(artikelen) < 5:
                artikelen.clear()  # restjes van de inhoudsopgave
            opschrift = re.sub(r"\s*\(в редакции.*$", "", a.group(3)).strip() or None
            pad = " › ".join(niveaus[n] for n in _NIVEAU if n in niveaus) or None
            continue
        k = _KOP.match(regel)
        if k:
            sluit()
            niveau = k.group(1).upper()
            for lager in _NIVEAU[_NIVEAU.index(niveau):]:
                niveaus.pop(lager, None)
            niveaus[niveau] = regel
            # "Глава первая" heeft de titel op de regel erna
            open_kop = niveau if len(regel.split()) <= 2 else None
            continue
        if open_kop and regel.isupper():
            niveaus[open_kop] += " " + regel
            continue
        open_kop = None
        if nummer is not None:
            alineas.append(regel)
        elif not artikelen:
            datums += _datums(regel)
            # zonder datum in het opschrift telt het laatste jaar van het staatsblad (Ахбори …, 2016 г.)
            jaren += re.findall(r"((?:19|20)\d{2}) г\.", regel)
    sluit()
    if not artikelen:
        raise ValueError(f"ncz.tj: geen artikelen in {wet_id}")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=max(datums or [f"{j}-01-01" for j in jaren], default=date.today().isoformat()),
                      bron_url=bron_url, artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = BASIS + quote(PAGINAS[wet_id])
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
