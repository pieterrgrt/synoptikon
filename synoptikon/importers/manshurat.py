"""EG: de grondwet van Egypte als HTML van Manshurat Qanuniya (#203), een tweede bron.

manshurat.org is een archief van de Amerikaanse Universiteit in Caïro. robots.txt: Crawl-delay 10, /node/ toegestaan. De
site behoudt rechten voor op opiniestukken, niet op wetteksten (/node/21612, 23-12-2026). Van de wetten zelf (Code civil
131/1948, node 69432) heeft de site alleen gescande pdf's zonder tekstlaag; de grondwet staat er als HTML.

Opbouw: per blok `<p><strong>المادة 12 (مضافة)</strong><br />tekst</p>`; koppen (`الباب`, `الفصل`) op dezelfde manier. Een paar
artikelen (4, 182, 183) staan midden in de alinea van het vorige en worden daar afgesplitst.
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd
from .http import client

URL = "https://manshurat.org/node/{}"
_ARTIKEL = re.compile(r"^(?:ال)?مادة\s*\(?(\d+)\)?\s*(مكرر\S*)?\s*(?:\([^)]*\))?\s*:?$")
_KOPPEN = (("الباب", 0), ("الفصل", 1), ("الفرع", 2))


def _regels(blok: str) -> list[str]:
    tekst = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<br\s*/?>|</(?:p|h\d|div|li)>", "\n", blok.replace("\n", " "))))
    regels = (re.sub("[\u200b-\u200f]", "", " ".join(r.replace("\xa0", " ").split())) for r in tekst.split("\n"))
    return [r for r in regels if r]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None, versie: str = "") -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    start = pagina.find('property="content:encoded"')
    if start < 0:
        raise ValueError(f"geen tekst op manshurat.org/node/{wet_id}")
    inhoud = pagina[pagina.find(">", start) + 1:].split("</div>")[0]
    artikelen: list[Artikel] = []
    koppen: dict[int, str] = {}
    lopend: list[str] | None = None
    regels = _regels(inhoud)
    i = 0

    def nieuw(nummer: str) -> list[str]:
        artikelen.append(Artikel(nummer=nummer, tekst="", pad=" › ".join(koppen[k] for k in sorted(koppen)) or None))
        return []

    def sluit() -> None:
        if lopend is not None:
            artikelen[-1].tekst = "\n\n".join(lopend)

    while i < len(regels):
        regel = regels[i]
        i += 1
        rang = next((r for woord, r in _KOPPEN if regel.startswith(woord + " ") and len(regel) < 60), None)
        if m := _ARTIKEL.match(regel):
            sluit()
            lopend = nieuw(" ".join(filter(None, (m[1], m[2]))))
        elif rang is not None:
            sluit()
            lopend = None
            koppen = {k: v for k, v in koppen.items() if k < rang}
            koppen[rang] = regel
            while i < len(regels) and len(regels[i]) < 80 and not _ARTIKEL.match(regels[i]) \
                    and not any(regels[i].startswith(w + " ") for w, _ in _KOPPEN):
                koppen[rang] += " · " + regels[i]  # het opschrift staat op de regels eronder
                i += 1
        elif re.match(r"^مادة \D", regel) and lopend:
            break  # "مادة حذف": een wijzigingsbepaling na het laatste artikel, daarna de ondertekening
        elif lopend is not None:
            while True:
                volgende = str(int(artikelen[-1].nummer.split()[0]) + 1)
                voor, scheiding, regel = regel.partition(f" المادة {volgende} ")
                lopend.append(voor)
                if not (scheiding and voor.endswith(".")):
                    if scheiding:
                        lopend[-1] += scheiding + regel  # een verwijzing, geen nieuw artikel
                    break
                sluit()
                lopend = nieuw(volgende)
    sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=bron_url or URL.format(wet_id),
                      artikelen=[a for a in artikelen if a.tekst], ruw=data, ruw_extensie="html")


VERSIES = {"14675": "met de wijzigingen van 2019"}


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(URL.format(wet_id))
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel, versie=VERSIES.get(wet_id, ""))
