"""VN: wetten uit de Công báo, het officiële publicatieblad van Vietnam (congbao.chinhphu.vn) (#317).

Het id is de paginanaam onder ``/van-ban/``. De pagina linkt naar de pdf's met tekstlaag van het
blad; een lange wet staat over twee nummers en dus in twee pdf's. De downloadlinks veranderen per
bezoek, daarom wordt eerst de pagina opgehaald. robots.txt: ``Allow: /`` (23-12-2026).
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd, pdftekst
from .http import client

BASIS = "https://congbao.chinhphu.vn/van-ban"
_PDF = re.compile(r'href="(https://[^"]*/api/download/stream\?[^"]*\.pdf)"', re.I)
# in de grondwet staat het nummer alleen op de regel, zonder punt
_KOP = re.compile(r"^Điều\s+(\d{1,4})(?:\.(?:\s+(.*))?)?$")
_NIVEAU = re.compile(r"^(PHẦN THỨ [^\W\d_]+(?: [^\W\d_]+)?|Phần thứ [^\W\d_]+(?: [^\W\d_]+)?|CHƯƠNG [IVXL]+|Chương [IVXL]+|MỤC \d+|Mục \d+|TIỂU MỤC \d+|Tiểu mục \d+)\.?\s*(.*)$")
_RANG = {"PHẦN": 0, "CHƯƠNG": 1, "MỤC": 2, "TIỂU": 3}
_BLADKOP = re.compile(r"^(?:(?:\d{1,4}\s*)?CÔNG BÁO/Số.*|\d{1,4})$")
# De slotformule van de Nationale Vergadering sluit de wet; wat volgt zijn andere stukken uit hetzelfde nummer.
_SLOT = re.compile(r"^(?:Bộ luật|Luật|Hiến pháp) này (?:đã )?được Quốc hội\b")
_ALINEA = re.compile(r"^(?:\d{1,2}\.|[a-zđ]\))\s")


def _tekst(regels: list[str]) -> str:
    alineas: list[str] = []
    for regel in regels:
        if not alineas or _ALINEA.match(regel) or alineas[-1].endswith((".", ":", ";")):
            alineas.append(regel)
        else:
            alineas[-1] += " " + regel
    return "\n\n".join(alineas)


def artikelen(regels: list[str]) -> list[Artikel]:
    """Artikelen op volgorde: een kop telt alleen als het nummer op het vorige volgt."""
    uit: list[tuple[Artikel, list[str]]] = []
    niveaus: dict[int, str] = {}
    lopend: list[str] | None = None
    open_opschrift = open_niveau = None
    for regel in regels:
        regel = " ".join(regel.split())
        if not regel or _BLADKOP.match(regel):
            continue
        if _SLOT.match(regel) and uit:
            break
        kop = _KOP.match(regel)
        if kop and int(kop.group(1)) == len(uit) + 1:
            open_opschrift = Artikel(nummer=kop.group(1), opschrift=kop.group(2) or None, tekst="",
                                     pad=" › ".join(niveaus[r] for r in sorted(niveaus)) or None)
            lopend = []
            uit.append((open_opschrift, lopend))
            open_niveau = None
            continue
        niveau = _NIVEAU.match(regel)
        if niveau and (not niveau.group(2) or niveau.group(2) == niveau.group(2).upper()):
            rang = _RANG[niveau.group(1).split()[0].upper()]
            for r in [r for r in niveaus if r >= rang]:
                del niveaus[r]
            niveaus[rang] = regel.rstrip(" .")
            open_niveau, lopend, open_opschrift = rang, None, None
        elif open_niveau is not None:
            if regel == regel.upper():
                niveaus[open_niveau] += " " + regel
        elif lopend is not None:
            # een opschrift loopt door op de volgende regel, die dan met een kleine letter begint
            if not lopend and open_opschrift.opschrift and regel[0].islower():
                open_opschrift.opschrift += " " + regel
            else:
                lopend.append(regel)
    for artikel, tekst in uit:
        artikel.tekst = _tekst(tekst) or artikel.opschrift or ""
    return [a for a, _ in uit if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    """``data`` is de tekst van de pdf's achter elkaar (utf-8)."""
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id, versie="zoals gepubliceerd in de Công báo; latere wijzigingen niet verwerkt",
        bron_url=f"{BASIS}/{wet_id}.htm", artikelen=artikelen(data.decode("utf-8").split("\n")), ruw=data, ruw_extensie="txt",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(f"{BASIS}/{wet_id}.htm")
        r.raise_for_status()
        links = list(dict.fromkeys(html.unescape(u) for u in _PDF.findall(r.text)))
        # alleen de bestanden van de wet zelf: de pagina kan ook naar andere stukken linken
        # oudere pagina's linken de losse wet, soms alleen hele nummers van het blad
        nummer = re.search(r"so-(\d.+)-\d+$", wet_id)
        if nummer:
            stam = nummer.group(1).replace("-", "_").upper()
            links = [u for u in links if stam in u.upper().replace("-", "_")] or links
        if not links:
            raise ValueError(f"geen pdf op {BASIS}/{wet_id}.htm")
        regels: list[str] = []
        for link in links:
            r = c.get(link)
            r.raise_for_status()
            regels += [regel for pagina in pdftekst.regels(r.content) for regel in pagina]
    return parse("\n".join(regels).encode("utf-8"), wet_id, titel=titel)
