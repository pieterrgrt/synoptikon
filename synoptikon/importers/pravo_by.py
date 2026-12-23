"""BY: Nationaal juridisch internetportaal van Wit-Rusland (pravo.by), geconsolideerde HTML ("в актуальном состоянии").

`https://pravo.by/document/?guid=3871&p0={id}` geeft de geldende tekst van één wet in één pagina (Russisch). Het
`p0` bepaalt het document (`hk9800218` = Burgerlijk Wetboek, `hk9900238` = Burgerlijk Proceswetboek, `H10200090` =
Consumentenwet, `V19402875` = Grondwet); `guid` is het startdocument van de pagina en mag vast blijven. robots.txt
(22-12-2026) laat `/document/` toe en verbiedt alleen zoekopdrachten en printweergaven.

Opbouw: elk element is een `<p class="KLASSE" id="N">`. Klassen: `titlek` (titel), `zagrazdel` (РАЗДЕЛ),
`podrazdel` (ПОДРАЗДЕЛ), `chapter` (ГЛАВА), `paragraph` (§), `article` (`Статья N. Opschrift`), `articleintext`
(Grondwet: `<span class="articlec">Статья N</span>. tekst`), `point`, `underpoint` en `newncpi` (alinea).
Een bijlage (`append1`, ГПК) met eigen artikelnummering wordt niet opgenomen; `Статья 39<sup>1</sup>` wordt 39-1.
Het overzicht vooraan (`contenttext`), de wijzigingenlijst (`changei`, `changeadd`), voetnoten (`snoski`,
`snoskiline`, die midden in de tekst staan) en de preambule vóór het eerste artikel blijven buiten de artikelen. De versie is de datum van de
jongste wijzigingswet uit de lijsten `changeadd` en `changeutrs` (Russische maandnaam), anders de datum van vandaag.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

URL = "https://pravo.by/document/?guid=3871&p0={id}"

_P = re.compile(r'<p class="(\w+)"[^>]*>(.*?)</p>', re.S)
_ARTIKEL = re.compile(r"^Статья\s+(\d+(?:-\d+)?)\s*\.?\s*(.*)$", re.S)
_MAANDEN = {m: i for i, m in enumerate(
    "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split(), 1)}
_DATUM = re.compile(r"от\s+(\d{1,2})\s+(" + "|".join(_MAANDEN) + r")\s+(\d{4})\s*г")
_KOPPEN = {"zagrazdel": 1, "podrazdel": 2, "chapter": 3, "paragraph": 4}
_ALINEA = {"point", "underpoint", "newncpi", "nonumheader"}


def _schoon(inner: str, sep: str = " ") -> str:
    inner = re.sub(r"<sup>\s*(\d+)\s*</sup>", r"-\1", inner)  # Статья 39<sup>1</sup> = artikel 39-1
    inner = re.sub(r"<br\s*/?>", sep, inner, flags=re.I)
    tekst = html.unescape(re.sub(r"<[^>]+>", "", inner))
    return re.sub(r"\s+", " ", tekst.replace("\xa0", " ")).strip()


def _versie(wijzigingen: list[str]) -> str:
    datums = [f"{int(j):04d}-{_MAANDEN[m]:02d}-{int(d):02d}" for w in wijzigingen for d, m, j in _DATUM.findall(w)]
    return max(datums) if datums else date.today().isoformat()


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    artikelen: list[Artikel] = []
    koppen: dict[int, str] = {}
    wijzigingen: list[str] = []
    gevonden_titel = None
    nummer = opschrift = pad = None
    alineas: list[str] = []

    def sluit() -> None:
        nonlocal nummer, opschrift, pad, alineas
        if nummer is not None and (alineas or opschrift):
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas) or opschrift, opschrift=opschrift, pad=pad))
        nummer = opschrift = pad = None
        alineas = []

    for klasse, inner in _P.findall(pagina):
        if klasse == "append1":
            break  # bijlagen met eigen artikelnummering (ГПК), geen deel van de code zelf
        if klasse in ("changeadd", "changeutrs"):
            wijzigingen.append(_schoon(inner))
        elif klasse == "titlek":
            gevonden_titel = gevonden_titel or _schoon(inner)
        elif klasse in _KOPPEN:
            sluit()
            d = _KOPPEN[klasse]
            koppen = {k: v for k, v in koppen.items() if k < d}
            koppen[d] = _schoon(inner, " – ")
        elif klasse == "article":
            sluit()
            m = _ARTIKEL.match(_schoon(inner))
            if m:
                nummer, opschrift = m.group(1), (m.group(2).strip() or None)
                pad = " › ".join(v for _, v in sorted(koppen.items())) or None
        elif klasse == "articleintext":
            sluit()
            m = _ARTIKEL.match(_schoon(inner))
            if m:
                nummer, pad = m.group(1), " › ".join(v for _, v in sorted(koppen.items())) or None
                if m.group(2):
                    alineas.append(m.group(2))
        elif klasse in _ALINEA and nummer is not None:
            t = _schoon(inner)
            if t:
                alineas.append(t)
    sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or gevonden_titel or wet_id, versie=_versie(wijzigingen),
                      bron_url=bron_url or URL.format(id=wet_id), artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """`wet_id`: de `p0` van pravo.by, bijv. 'hk9800218' (Гражданский кодекс)."""
    url = URL.format(id=wet_id)
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
