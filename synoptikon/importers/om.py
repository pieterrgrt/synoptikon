"""OM: de kernwetten van Oman als HTML van qanoon.om, een tweede bron (#272).

De officiële wettenbank (mjla.gov.om) geeft alleen pdf's waaruit de Arabische tekst verminkt komt (letters en woorden
door elkaar). qanoon.om toont dezelfde teksten als HTML, en van gewijzigde wetten een geconsolideerde versie
(`/p/<jaar>/l<nummer>/`, anders `/p/<jaar>/rd<nummer>/`). Voorwaarden (https://qanoon.om/aboutqanoon/, gelezen
op 23-12-2026): de teksten zijn in Oman publiek domein en mogen "gratis en zonder beperkingen" worden gebruikt,
gekopieerd en verspreid; de site is geen officiële bron. robots.txt sluit alleen /wp-admin/ uit.

Opbouw van `<div class="entry-content">`: eerst het uitvaardigingsdecreet (`المادة الأولى` …, telt niet mee), dan
koppen en artikelen. Een artikel begint met een `<h3>` `المادة (٥)`; de alinea's erna zijn zijn tekst. Andere
`<h3>`'s zijn koppen (`الباب`, `الفصل` …). Voetnoten (`[١] …`) vallen weg.

Versie: het hoogste jaar van een wijzigingsbesluit in de voetnoten, anders het jaar van de wet.
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://qanoon.om/p/"

_BLOK = re.compile(r"<(p|h[1-6]|li|td)\b[^>]*>(.*?)</\1>", re.S)
_ARTIKEL = re.compile(r"^(?:ال)?مادة\s*\(\s*(\d+)\s*(مكررا?(?:\s*\(?\s*\d+\s*\)?)?)?\s*\)\s*(مكررا?(?:\s*\(\s*\d+\s*\))?)?"
                      r"\s*(?:\[\d+\])?$")
# In het Burgerlijk Wetboek staat een kopje soms in dezelfde alinea vóór het artikel: "… أحكام عامة المادة (١)".
_ERACHTER = re.compile(r"^(.*?)\s+المادة\s*\(\s*(\d+)\s*\)$")
_VOETNOOT = re.compile(r"^\[\d+\]")
_NOOT = r"\s*\[[0-9٠-٩]+\]"
# Rang van een kop: een nieuw boek of hoofdstuk wist wat eronder hing.
_KOPPEN = (("الكتاب", 0), ("القسم", 1), ("الباب", 2), ("الفصل", 3), ("الفرع", 4))


def _schoon(inner: str) -> str:
    inner = re.sub(r"<br\s*/?>", " · ", inner)
    tekst = html.unescape(re.sub(r"<[^>]+>", "", inner)).replace("\xa0", " ")
    tekst = re.sub("[\u200b-\u200f]", "", tekst)
    # Twee regeleinden achter elkaar geven anders "· ·" in een kop.
    return re.sub(r"(?: ·){2,}", " ·", re.sub(r"\s+", " ", tekst)).strip(" ·")


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    start = pagina.find('class="entry-content')
    inhoud = pagina[start:] if start >= 0 else ""
    einde = inhoud.find("</div><!-- .entry-content")
    inhoud = inhoud[:einde] if einde >= 0 else inhoud

    artikelen: list[Artikel] = []
    koppen: dict[int, str] = {}
    nummer: str | None = None
    pad: str | None = None
    alineas: list[str] = []
    jaren = [int(wet_id.split("/")[0])]

    def sluit() -> None:
        nonlocal nummer, alineas
        if nummer is not None and alineas:
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas), pad=pad))
        nummer, alineas = None, []

    def rang(tekst: str) -> int | None:
        # Met een spatie erachter: "القسمة" (de verdeling) is geen "القسم" (afdeling).
        return next((r for woord, r in _KOPPEN if tekst.startswith(woord + " ")), None)

    def zet_kop(tekst: str) -> bool:
        nonlocal koppen
        tekst = re.sub(_NOOT, "", tekst).strip(" ·")
        if rang(tekst) is None:
            return False
        # Eén alinea kan meer niveaus dragen ("الباب الأول · … · الفصل الأول · …"): elk niveau apart.
        niveaus: list[tuple[int, list[str]]] = []
        for deel in tekst.split(" · "):
            if (r := rang(deel)) is not None:
                niveaus.append((r, [deel]))
            else:
                niveaus[-1][1].append(deel)
        for r, delen in niveaus:
            koppen = {k: v for k, v in koppen.items() if k < r}
            koppen[r] = " · ".join(delen)
        return True

    vorige = 0
    for tag, inner in _BLOK.findall(inhoud):
        tekst = _schoon(inner)
        if not tekst:
            continue
        if _VOETNOOT.match(tekst):
            # "[١] … بموجب المرسوم السلطاني رقم ٥ / ٢٠٢٢": het jaartal staat achter de schuine streep.
            jaren += [int(j) for j in re.findall(r"/\s*((?:19|20)\d{2})", tekst.translate(_CIJFERS))]
            continue
        if not any(c.isalpha() for c in tekst):
            continue  # onder het laatste artikel staan zoekwoorden als "29/2013 2013/29"
        westers = tekst.translate(_CIJFERS)
        m = _ARTIKEL.match(westers)
        kop = tekst if tag != "p" or len(tekst) <= 120 else ""
        if not m and (voor := _ERACHTER.match(westers)) and int(voor[2]) == vorige + 1:
            # Alleen het volgende nummer: een zin die op een verwijzing eindigt, is geen artikel.
            zet_kop(tekst[:len(voor[1])].strip())
            sluit()
            nummer, vorige = voor[2], int(voor[2])
            pad = " › ".join(koppen[k] for k in sorted(koppen)) or None
        elif m:
            sluit()
            # Tikfout in de bron (Handelswetboek: "245" waar 425 staat): ver terug in de telling is het volgende nummer.
            n = vorige + 1 if int(m[1]) < vorige - 100 else int(m[1])
            vorige = n
            extra = m[2] or m[3]
            nummer = f"{n} {' '.join(extra.split())}" if extra else str(n)
            pad = " › ".join(koppen[k] for k in sorted(koppen)) or None
        elif zet_kop(kop) or tag.startswith("h"):
            sluit()
        elif nummer is not None:
            alineas.append(re.sub(_NOOT, "", tekst))
    sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=str(max(jaren)),
                      bron_url=bron_url or f"{BASIS}{wet_id}/", artikelen=artikelen, ruw=data, ruw_extensie="html")


_CIJFERS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = f"{BASIS}{wet_id}/"
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
