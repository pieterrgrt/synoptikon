"""MN: legalinfo.mn (Geïntegreerd systeem van juridische informatie van Mongolië), wetten als HTML.

`https://legalinfo.mn/mn/detail/{id}` geeft een geconsolideerde wet in één pagina (Mongools, Cyrillisch schrift).
Na `maincontenter` volgt per element een `<div class="w-100 pull-left responsive_mobile …" data-parentid="…"
data-pp="N" style="…text-align: X;">`. Een artikelkop heeft de klasse `msg_head` (`1 дүгээр зүйл. Titel`, of in de
Grondwet een rangtelwoord: `Нэгдүгээр зүйл.`); de alinea's van dat artikel hebben diens id als `data-parentid`.
Delen en hoofdstukken zijn gecentreerde elementen: `I ХЭСЭГ`, `I ДЭД ХЭСЭГ` en `НЭГДҮГЭЭР БҮЛЭГ`, telkens gevolgd
door een gecentreerde titel. De preambule en de titelblokken vóór het eerste artikel vallen weg.
robots.txt geeft 404 (22-12-2026): geen beperkingen opgegeven.

Een artikelkop met rangtelwoord (de Grondwet) krijgt het volgnummer van het artikel in de tekst; een ingevoegd
artikel (`42 1 дүгээр зүйл`, `Арван ес 1 дүгээр зүйл`) krijgt `42-1`, `19-1`. De versiedatum is de datum van aanneming bovenaan de wet (de
bron dateert wijzigingen niet apart); ontbreekt die, dan de datum van vandaag.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://legalinfo.mn/mn/detail/"
_ELEM = re.compile(r'<div class="w-100 pull-left responsive_mobile ?([^"]*)" data-parentid="(\d*)" id="(\d+)"'
                   r'[^>]*?style="([^"]*)"[^>]*>(.*?)</div>', re.S)
_ARTIKEL = re.compile(r"^(\d+)(?:\s+(\d+))?\s*(?:дугаар|дүгээр)\s+зүйл\b", re.I)
_RANG = re.compile(r"^\D+?(?:\s(\d+))?\s*(?:дугаар|дүгээр)\s+зүйл\.", re.I)
_TITEL = re.compile(r"<title>(.*?)</title>", re.S | re.I)
_DATUM = re.compile(r"(\d{4})\s*оны\s*(\d{1,2})\s*(?:дугаар|дүгээр)\s*сарын\s*(\d{1,2})")
_NIVEAU = re.compile(r"^(?:[IVXL]+\s+|[А-ЯӨҮ]+\s+)?(ДЭД ХЭСЭГ|ХЭСЭГ|БҮЛЭГ)$")


def _schoon(inner: str) -> str:
    inner = re.sub(r"<br\s*/?>", " ", inner, flags=re.I)
    tekst = html.unescape(re.sub(r"<[^>]+>", " ", inner))
    return re.sub(r"\s+", " ", tekst.replace("\xa0", " ")).strip()


def _versie(blokken: list[str]) -> str:
    for t in blokken[:6]:
        d = _DATUM.search(t)
        if d:
            return f"{int(d.group(1)):04d}-{int(d.group(2)):02d}-{int(d.group(3)):02d}"
    return date.today().isoformat()


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    gevonden_titel = None
    m = _TITEL.search(pagina)
    if m:
        gevonden_titel = _schoon(m.group(1)) or None
    start = pagina.find("maincontenter")
    delen: dict[str, str] = {}  # niveau → "label titel"
    wacht: str | None = None    # niveau waarvan de titel nog moet volgen
    artikelen: list[Artikel] = []
    nummer = pad = None
    kop_id = None
    alineas: list[str] = []
    volg = 0
    eerste = []

    def sluit() -> None:
        nonlocal nummer, pad, alineas, kop_id
        if nummer is not None and alineas:
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas), pad=pad))
        nummer = pad = kop_id = None
        alineas = []

    for e in _ELEM.finditer(pagina, max(start, 0)):
        klasse, ouder, eid, stijl, inner = e.groups()
        tekst = _schoon(inner)
        if not tekst:
            continue
        if len(eerste) < 6:
            eerste.append(tekst)
        if "msg_head" in klasse:
            sluit()
            a = _ARTIKEL.match(tekst)
            r = None if a else _RANG.match(tekst)
            if a:
                nummer = a.group(1) + (f"-{a.group(2)}" if a.group(2) else "")
            elif r and r.group(1):  # ingevoegd artikel: `Арван ес 1 дүгээр зүйл` = 19-1
                nummer = f"{volg}-{r.group(1)}"
            elif r:
                volg += 1
                nummer = str(volg)
            else:
                continue
            kop_id = eid
            pad = " › ".join(delen[k] for k in ("ХЭСЭГ", "ДЭД ХЭСЭГ", "БҮЛЭГ") if k in delen) or None
        elif "center" in stijl.lower() and ouder == "":
            n = _NIVEAU.match(tekst)
            if n:
                sluit()
                niveau = n.group(1)
                wacht = niveau
                delen[niveau] = tekst
                if niveau == "ХЭСЭГ":
                    delen.pop("ДЭД ХЭСЭГ", None)
                    delen.pop("БҮЛЭГ", None)
                elif niveau == "ДЭД ХЭСЭГ":
                    delen.pop("БҮЛЭГ", None)
            elif wacht:
                delen[wacht] = f"{delen[wacht]}. {tekst}"
                wacht = None
        elif nummer is not None and ouder == kop_id:
            alineas.append(tekst)
    sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or (gevonden_titel or f"Закон {wet_id}").title(),
                      versie=_versie(eerste), bron_url=bron_url or BASIS + wet_id,
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = BASIS + wet_id
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
