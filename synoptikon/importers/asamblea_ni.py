"""NI: de wettendatabank van de Asamblea Nacional (legislacion.asamblea.gob.ni, "Normaweb").

Elke wet staat op één pagina als HTML. Een artikel begint met "Artículo 12"; in de procescode en de
consumentenwet staat het opschrift op dezelfde regel. Het burgerlijk wetboek heeft voetnoten van de redactie
tussen de artikelen. De site heeft geen robots.txt (23-12-2026). Het wetboek van koophandel staat er alleen als
uitgave uit 1949 met commentaar tussen de artikelen en is daarom niet overgenomen.
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd, pdfwet
from .http import client
from .ordenjuridico import _NIVEAU, GECENTREERD

BASIS = "http://legislacion.asamblea.gob.ni/normaweb.nsf/"
# id -> (pad, versie zoals de tekst zelf of de uitgave die noemt)
BRONNEN: dict[str, tuple[str, str]] = {
    "ni-constitucion": ("b34f77cd9d23625e06257265005d21fa/76aede617857465d06258c360052b2e4",
                        "texto íntegro, La Gaceta núm. 32 del 18 de febrero de 2025"),
    "ni-civil": ("3133c0d121ea3897062568a1005e0f89/2ee770725dc6a5fd062584c1005e7de7",
                 "cuarta edición oficial, 2019"),
    "ni-procesal-civil": ("9e314815a08d4a6206257265005d21f9/b274b5d3308512c206257e9a006edfb8",
                          "Ley 902, texto publicado en 2015"),
    "ni-consumidor": ("3133c0d121ea3897062568a1005e0f89/4c237a88d8224586062589410069180c",
                      "Ley 842, texto consolidado al 25 de noviembre de 2021"),
}
_KOP = re.compile(r"^Art[íi]culo\s+(\d+)(?:\s+(bis|ter|qu[aá]ter)\b)?\s*[.\-–]*\s*(.*)$", re.I)
_VOETNOOT = re.compile(r"^\d{1,4}\s+(?=[A-ZÁÉÍÓÚ“\"(])")
# voetnootcijfer dat aan een woord of leesteken plakt ("Personas21", "Código32.")
_CIJFER = re.compile(r"(?:(?<=[a-záéíóúñIVXL”)])|(?<=[a-záéíóúñ”)][.,;:]))\d{1,4}(?=$|[\s.,;:])")


# een voetnootcijfer in superscript of in een eigen klein lettertype: ook achter een cijfer ("artículo 510" + "87")
_NOOTCIJFER = re.compile(r"(?is)<sup>(?:\s|<[^>]+>)*\d{1,4}(?:\s|<[^>]+>)*</sup>|<font size=\"1\"[^>]*>\s*\d{1,4}\s*</font>")
_NOOT = "\x02"

# ondertekening en de voet van de pagina: niet bij het laatste artikel
_SLOT = re.compile(r"^(?:Dad[oa] en (?:la ciudad|la Sala|el Salón)|Por tanto:?\s*(?:Téngase|$)|Avenida Peatonal|Enviar sus comentarios|ANEXOS?\b|Anexos?\s*$)")
# geschrapte artikelen in het burgerlijk wetboek: "Artículo 199 hasta el artículo 282 (inclusive)."
_REEKS = re.compile(r"^hasta (?:el )?(?:art[íi]culo )?(\d+)", re.I)

_MEER = re.compile(r"^Art[íi]culos \d+ (?:al|hasta(?: el)?|y) (\d+)", re.I)


def _pagina(pad: str) -> str:
    return f"{BASIS}{pad}?OpenDocument="


def regels(document: str) -> list[str]:
    document = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", document)
    document = _NOOTCIJFER.sub(_NOOT, document)
    document = re.sub(r"(?is)<div align=[\"']?center[\"']?>(.*?)</div>", _gecentreerd, document)
    document = re.sub(r"(?i)<br\b[^>]*>|</?(?:p|div|h\d|li|tr)\b[^>]*>", "\n", document)
    schoon = (" ".join(html.unescape(re.sub(r"<[^>]+>", "", r)).split()) for r in document.split("\n"))
    # een cijfer vooraan de regel is het nummer van de voetnoot zelf: dan vervalt de hele regel
    return [_CIJFER.sub("", re.sub(rf"\s*{_NOOT}", "", r)) for r in schoon
            if r.strip(GECENTREERD + _NOOT + " ") and not r.startswith(_NOOT) and not _VOETNOOT.match(r)]


def _gecentreerd(blok: re.Match) -> str:
    """Elke vette regel van een gecentreerd blok krijgt het kenteken van een kop."""
    delen = re.split(r"(?i)<br\b[^>]*>", blok[1].replace("\n", " "))
    return "\n" + "\n".join(GECENTREERD + d if re.search(r"(?i)<b\b", d) else d for d in delen) + "\n"


def artikelen(lijst: list[str], opschriften: bool = True) -> list[Artikel]:
    """`opschriften`: staat er een opschrift achter het nummer? In het burgerlijk wetboek niet.

    Een nummer telt als het op het vorige volgt (met een kleine sprong): anders is het een aanhaling."""
    uit: list[tuple[Artikel, list[str]]] = []
    niveaus: dict[int, str] = {}
    gecentreerd = [r.startswith(GECENTREERD) for r in lijst]
    lijst = [r.lstrip(GECENTREERD + " ") for r in lijst]
    vorige, lopend, i = 0, None, 0
    while i < len(lijst):
        regel = lijst[i]
        kop = _KOP.match(regel)
        if uit and _SLOT.match(regel):
            break
        if kop and (reeks := _REEKS.match(kop[3])):
            vorige, lopend = int(reeks[1]), None
        elif (meer := _MEER.match(regel)) and vorige < int(meer[1]):
            vorige, lopend = int(meer[1]), None
        elif kop and (vorige < int(kop[1]) <= vorige + 10 or (kop[2] and int(kop[1]) == vorige)):
            vorige = int(kop[1])
            rest = kop[3]
            opschrift = rest if opschriften and rest and len(rest) < 150 and rest[-1] not in ".:;,”\"" else None
            lopend = [] if opschrift or not rest else [rest]
            uit.append((Artikel(nummer=kop[1] + (f" {kop[2].lower()}" if kop[2] else ""), opschrift=opschrift, tekst="",
                                pad=" › ".join(niveaus[r] for r in sorted(niveaus)) or None), lopend))
        elif niveau := _NIVEAU.match(regel):
            rang = pdfwet._RANG.get(niveau[1].upper(), 4)
            titel = niveau[3].strip(" .-–")
            volgende = lijst[i + 1] if i + 1 < len(lijst) else ""
            if not titel and not _KOP.match(volgende) and not _NIVEAU.match(volgende):
                titel, i = volgende, i + 1
            niveaus = {r: t for r, t in niveaus.items() if r < rang}
            niveaus[rang] = f"{niveau[1]} {niveau[2]} {titel}".strip()
            lopend = None
        elif gecentreerd[i]:
            lopend = None  # tussenkop ("De la pesca")
        elif lopend is not None:
            lopend.append(regel)
        i += 1
    for artikel, tekst in uit:
        if not opschriften and len(tekst) > 1 and re.fullmatch(r"Del? [^.;:]{3,90}", tekst[-1]):
            tekst.pop()  # tussenkop die de bron niet centreert (na art. 3160)
        artikel.tekst = "\n\n".join(tekst) or artikel.opschrift or ""
    return [a for a, _ in uit if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    pad, versie = BRONNEN[wet_id]
    lijst = artikelen(regels(data.decode("utf-8", errors="replace")), opschriften=wet_id != "ni-civil")
    if not lijst:
        raise RuntimeError(f"Normaweb {wet_id}: geen artikelen gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=_pagina(pad), artikelen=lijst,
                      ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(_pagina(BRONNEN[wet_id][0]))
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel)
