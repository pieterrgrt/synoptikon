"""DJ: Journal officiel van Djibouti via de WordPress-API van journalofficiel.dj (#318).

``/wp-json/wp/v2/texte-juridique/<id>`` geeft de tekst zoals afgekondigd (niet geconsolideerd). Bij de grote
wetboeken van 2018 staat de bijlage er niet in; die staan daarom niet in het register. robots.txt sluit alleen
``/wp-admin/`` uit (23-12-2026).
"""
from __future__ import annotations

import html
import json
import re

from . import Artikel, Geparseerd
from .http import client

API = "https://www.journalofficiel.dj/wp-json/wp/v2/texte-juridique"
_KOP = re.compile(r"^(?:Artic[l1]e|ARTICLE|Art\.)\s*(\d{1,4}(?:er)?(?:\s?(?:bis|ter|quater))?)\s*(?:[:.]\s*[–—-]?|[–—-])\s*(.*)$")
_NIVEAUS = {"PARTIE": 0, "LIVRE": 1, "TITRE": 2, "CHAPITRE": 3, "SECTION": 4, "PARAGRAPHE": 5}
_NIVEAU = re.compile(r"^(?:(?:[IVX]+(?:ère|ème|er)|\d(?:ère|ème)|PREMIÈRE|DEUXIÈME|TROISIÈME)\s+(PARTIE)|(LIVRE|TITRE|CHAPITRE|Chapitre|SECTION|Section|PARAGRAPHE|Paragraphe)\s*:?\s*(?:[\dIVXLC]+(?:er|ère)?|PREMIER|PREMIÈRE|DEUXI[ÈE]ME|TROISI[ÈE]ME|QUATRI[ÈE]ME|CINQUI[ÈE]ME|SIXI[ÈE]ME|UNIQUE|DEUX|TROIS|QUATRE|CINQ|SIX|SEPT|HUIT|NEUF|DIX|ONZE|DOUZE|TREIZE)\b.*)$")


def regels(inhoud: str) -> list[str]:
    tekst = re.sub(r"<br\s*/?>|</p>|</li>|</tr>|</h\d>", "\n", inhoud)
    tekst = html.unescape(re.sub(r"<[^>]+>", "", tekst)).replace("\xa0", " ")
    return [r for r in (" ".join(x.split()) for x in tekst.split("\n")) if r]


def artikelen(invoer: list[str]) -> list[Artikel]:
    uit: list[tuple[Artikel, list[str]]] = []
    niveaus: dict[int, str] = {}
    lopend: list[str] | None = None
    open_niveau: int | None = None  # kop zonder titel, of titel over meer regels in hoofdletters
    for regel in invoer:
        kop = _KOP.match(regel)
        if kop:
            nummer = re.sub(r"er\b", "", kop.group(1)) if kop.group(1).endswith("er") else kop.group(1)
            lopend = [kop.group(2)] if kop.group(2) else []
            pad = " › ".join(niveaus[r] for r in sorted(niveaus)) or None
            uit.append((Artikel(nummer=nummer, tekst="", pad=pad), lopend))
            open_niveau = None
            continue
        niveau = _NIVEAU.match(regel)
        if niveau:
            rang = _NIVEAUS[(niveau.group(1) or niveau.group(2)).upper()]
            for r in [r for r in niveaus if r >= rang]:
                del niveaus[r]
            niveaus[rang] = regel
            open_niveau, lopend = rang, None
            continue
        if open_niveau is not None and (regel == regel.upper() or lopend is None and len(regel) < 90 and regel[-1] not in ".;:"):
            niveaus[open_niveau] += " " + regel
        elif lopend is not None:
            lopend.append(regel)
    for artikel, tekst in uit:
        artikel.tekst = "\n\n".join(tekst)
    return [a for a, _ in uit if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    post = json.loads(data)
    return Geparseerd(
        wet_id=wet_id, titel=titel or html.unescape(post["title"]["rendered"]),
        versie=f"zoals afgekondigd ({post['date'][:10]})", bron_url=post["link"],
        artikelen=artikelen(regels(post["content"]["rendered"])), ruw=data, ruw_extensie="json",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(f"{API}/{wet_id}", params={"_fields": "id,date,link,title,content"})
        r.raise_for_status()
        return parse(r.content, wet_id, titel=titel)
