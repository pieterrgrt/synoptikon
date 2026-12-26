"""CN: geldende wetten van de Volksrepubliek China uit de Chinese Wikisource (#485).

Een tweede bron: de officiële databank (flk.npc.gov.cn) sluit geautomatiseerd ophalen uit. Wetteksten zijn in China vrij
van auteursrecht (art. 5 Auteurswet); de pagina's staan onder CC BY-SA. robots.txt laat /wiki/<titel> toe en sluit /w/ en
/api/ (26-12-2026).

De hoofdpagina van een wet (zonder jaartal in de titel) toont de geldende versie; `wet_id` is die paginatitel. Opbouw:
koppen `<h2>` tot `<h5>` ("第一编　总则", "第一章　…"), en per artikel een alinea die begint met `<b>第一条</b>`; de alinea's
daarna zijn de volgende leden en onderdelen. Artikelen hebben geen opschrift. Nummers in cijfers, zoals in de
citeerregels: 1165, 120-1 (第一百二十条之一).

De preambule van de Grondwet en de bijlagen van het Wetboek van Strafrecht hebben geen artikelnummer en vallen weg. Omdat
iedereen een wiki kan bewerken, weigert `parse` een pagina waarop een artikelnummer ontbreekt of dubbel is, of een onbekende kop
tussen de artikelen staat. Ontbrekende slotartikelen merkt die controle niet op.

Versie: de laatste datum waarop de wet volgens het hoofd van de pagina is aangenomen of gewijzigd.
"""
from __future__ import annotations

import html
import re
from urllib.parse import quote

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://zh.wikisource.org/wiki/"
_CIJFER = {c: i for i, c in enumerate("零一二三四五六七八九")} | {"〇": 0, "两": 2}
_GETAL = "[零〇一二三四五六七八九十百千两]+"
_BLOK = re.compile(r"<h([2-5])\b[^>]*>(.*?)</h\1>|<p\b[^>]*>(.*?)</p>", re.S)
_ARTIKEL = re.compile(rf"^第({_GETAL})条(?:之({_GETAL}))?\s*(.*)$", re.S)
_DEEL = re.compile(rf"^第{_GETAL}(?:分编|编|章|节)")
_DATUM = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日(?=第?[^，。；（）至]{0,40}(?:全国人民代表大会|会议))")


def getal(s: str) -> int:
    """"一千一百六十五" → 1165, "十二" → 12."""
    totaal = cijfer = 0
    for c in s:
        if c in "十百千":
            totaal += (cijfer or 1) * {"十": 10, "百": 100, "千": 1000}[c]
            cijfer = 0
        else:
            cijfer = _CIJFER[c]
    return totaal + cijfer


def _schoon(s: str) -> str:
    s = re.sub(r"<(style|script|sup)\b.*?</\1>", "", s, flags=re.S)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\u200b", "")
    return re.sub(r"\s+", " ", s).strip()


def url(wet_id: str) -> str:
    return BASIS + quote(wet_id.replace(" ", "_"), safe="():,_-")


def _controleer(artikelen: list[Artikel], wet_id: str) -> None:
    """Hoofdnummers lopen door van 1 tot het laatste; ingevoegde artikelen (120-1) volgen op hun hoofdnummer."""
    vorige = (0, 0)
    for a in artikelen:
        hoofd, _, sub = a.nummer.partition("-")
        nu = (int(hoofd), int(sub or 0))
        if nu not in ((vorige[0] + 1, 0), (vorige[0], vorige[1] + 1)):
            raise ValueError(f"{wet_id}: artikel {a.nummer} volgt op {vorige[0]}-{vorige[1]}; pagina onvolledig of beschadigd")
        if not a.tekst:
            raise ValueError(f"{wet_id}: artikel {a.nummer} heeft geen tekst")
        vorige = nu
    if not artikelen:
        raise ValueError(f"{wet_id}: geen artikelen op de pagina")


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    inhoud = pagina.split('<div class="licenseContainer', 1)[0]
    artikelen: list[Artikel] = []
    niveaus: dict[int, str] = {}
    begin = len(inhoud)
    for m in _BLOK.finditer(inhoud):
        if m[1]:
            kop, rang = _schoon(m[2]), int(m[1])
            if re.fullmatch(r"附\s*则", kop):  # slotbepalingen zonder nummer staan naast de boeken, niet in het laatste
                niveaus = {rang: "附则"}
            elif _DEEL.match(kop):
                niveaus = {k: v for k, v in niveaus.items() if k < rang} | {rang: kop}
            elif artikelen:  # 附件: bijlagen; staan er nog artikelen na, dan zou de wet stil worden afgekapt
                if re.search(rf"<b>第{_GETAL}条", inhoud[m.end():]):
                    raise ValueError(f"{wet_id}: onbekende kop {kop!r} tussen de artikelen")
                break
            continue
        tekst = _schoon(m[3])
        a = _ARTIKEL.match(tekst) if "<b>第" in m[3] else None
        if a:
            begin = min(begin, m.start())
            nummer = str(getal(a[1])) + (f"-{getal(a[2])}" if a[2] else "")
            artikelen.append(Artikel(nummer=nummer, tekst=a[3], pad=" › ".join(niveaus[k] for k in sorted(niveaus)) or None))
        elif artikelen and tekst:
            artikelen[-1].tekst = f"{artikelen[-1].tekst}\n\n{tekst}".strip()
    _controleer(artikelen, wet_id)
    datums = [f"{j}-{int(mnd):02d}-{int(d):02d}" for j, mnd, d in _DATUM.findall(_schoon(inhoud[:begin]))]
    if not datums:
        raise ValueError(f"{wet_id}: geen datum van aanneming in het hoofd van de pagina")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=max(datums), bron_url=bron_url or url(wet_id),
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(url(wet_id))
        if r.status_code == 403:  # Wikimedia legt in de tekst uit waarom
            raise ValueError(f"zh.wikisource.org weigert (403): {' '.join(r.text.split())[:300]}")
        r.raise_for_status()
    return parse(r.content, wet_id, url(wet_id), titel)
