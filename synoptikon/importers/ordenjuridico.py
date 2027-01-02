"""MX: Orden Jurídico Nacional (ordenjuridico.gob.mx), de wettendatabank van het ministerie van Binnenlandse Zaken.

Elke federale wet staat op `/Documentos/Federal/html/wo<nr>.html` als geconsolideerde tekst ("texto vigente"),
uit Word geëxporteerd: één alinea per regel, een artikel begint met "Artículo 12.-". De site heeft geen
robots.txt en vermeldt "algunos derechos reservados" (23-12-2026). De tekst kan achterlopen op die van de
Cámara de Diputados; de versie noemt daarom de laatste hervorming die erin zit.
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd, pdfwet
from .http import client

BASIS = "https://www.ordenjuridico.gob.mx/Documentos/Federal/html/"
_ID = re.compile(r"^wo\d+$")
_ALINEA = re.compile(r"(?is)<p\b([^>]*)>(.*?)</p>")
_TABEL = re.compile(r"(?is)<table\b(?:(?!<table\b).)*?</table>")
GECENTREERD = "\x01"  # vooraan een gecentreerde, vette regel: een kop, nooit artikeltekst
_REEKS = (r"(?:bis|ter|qu[aá]ter|quintus|qu[ií]nquies|sexies|septies|octies|nonies|decies|undecies|duodecies|"
          r"terdecies|quaterdecies|quindecies)")
# "Artículo 1o.-", "ARTICULO 2°.-", "Artículo 1390 Bis 1.-", "Artículo 2448 A.-"
_KOP = re.compile(rf"^(?:Art[íi]culo|ART[ÍI]CULO)\s+(\d+)\s*(?:o\b|[°º])?\.?"
                  rf"(?:\s*-?\s*((?i:{_REEKS}))\b(?:\s+(\d+))?)?(?:\s*-?\s*([A-Z])\b)?\s*(?:[.:]\s*[-–]?|[-–])\s*(.*)$")
# aantekeningen van de redactie, geen wettekst: elke korte regel met "DOF 07-01-1988", en "Nota:"
_NOTITIE = re.compile(r"^(?=.{0,300}$).*\bDOF\s*[:,]?\s*\d{1,2}[-/]\d{1,2}[-/]\d{4}|^\(?Nota\b[^:]{0,40}:|"
                      r"^\(?Suspensi[óo]n provisional")
_SIC = re.compile(r"\s*\((?i:sic)\b[^)]*\)")
_SLOT = re.compile(r"^(?:ART[ÍI]CULOS )?TRANSITORIOS?\s*:?$", re.I)
# "Título Primero", "CAPITULO III": ook in kleine letters, dus niet `pdfwet._NIVEAU`
_NIVEAU = re.compile(r"(?i)^(libro|t[íi]tulo|cap[íi]tulo|secci[óo]n)\s+([IVXL]+|\w+[oa]|primer|tercer|[úu]nico)(?:\s+bis)?\b\s*(.{0,120})$")
_REFORMA = re.compile(r"[ÚU]ltima reforma.*?DOF\s*:?\s*(.*)$", re.I)


def _kaal(stuk: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", stuk)).split())


def alineas(document: str) -> list[str]:
    # een redactienota staat in een eigen kader, soms met een aangehaald artikel uit een andere wet erin
    document = _TABEL.sub(lambda m: "" if re.match(r"\(?Nota\b", _kaal(m[0])) else m[0], document)
    uit = []
    for kenmerken, inhoud in _ALINEA.findall(document):
        if tekst := _SIC.sub("", _kaal(inhoud)).strip():
            kop = re.search(r"(?i)align=[\"']?center", kenmerken) and re.search(r"(?i)<b\b", inhoud)
            uit.append(GECENTREERD + tekst if kop else tekst)
    return uit


def versie(regels: list[str]) -> str:
    for i, regel in enumerate(regels[:20]):
        if m := _REFORMA.search(regel):
            datum = m[1] or (regels[i + 1] if i + 1 < len(regels) else "")
            return f"texto vigente, última reforma DOF {datum}".strip()
    return "texto vigente"


def artikelen(regels: list[str]) -> list[Artikel]:
    """Tot de eerste kop "Transitorios": daarna volgen de overgangsartikelen van elke hervorming.

    Een lager nummer of een grote sprong is een aanhaling, geen nieuw artikel.
    """
    uit: list[tuple[Artikel, list[str]]] = []
    niveaus: dict[int, str] = {}
    gecentreerd = [r.startswith(GECENTREERD) for r in regels]
    regels = [r.lstrip(GECENTREERD + " ") for r in regels]
    vorige, lopend, i = 0, None, 0
    while i < len(regels):
        regel = regels[i]
        if uit and _SLOT.match(regel):
            break
        kop = _KOP.match(regel)
        if kop and vorige <= int(kop[1]) <= vorige + 30:
            vorige = int(kop[1])
            nummer = kop[1] + (f"-{kop[4]}" if kop[4] else "")
            if kop[2]:
                nummer += f" {kop[2].lower()}" + (f" {kop[3]}" if kop[3] else "")
            lopend = [kop[5]] if kop[5] else []
            uit.append((Artikel(nummer=nummer, opschrift=None, tekst="",
                                pad=" › ".join(niveaus[r] for r in sorted(niveaus)) or None), lopend))
        elif _NOTITIE.match(regel):
            pass
        elif niveau := _NIVEAU.match(regel):
            rang = pdfwet._RANG.get(niveau[1].upper(), 4)
            titel = niveau[3].strip(" .-–")
            volgende = regels[i + 1] if i + 1 < len(regels) else ""
            if not titel and not _KOP.match(volgende) and not _NOTITIE.match(volgende) and not _NIVEAU.match(volgende):
                titel, i = volgende, i + 1
            niveaus = {r: t for r, t in niveaus.items() if r < rang}
            niveaus[rang] = f"{niveau[1]} {niveau[2]} {titel}".strip()
            lopend = None
        elif gecentreerd[i]:
            lopend = None  # tussenkop in gewone letters ("De la Capacidad")
        elif regel == regel.upper() and len(regel) < 120 and regel[-1] not in ".;:," and any(c.isalpha() for c in regel):
            lopend = None  # tussenkop ("PARTE SEGUNDA", "DE LA INMATRICULACION")
        elif lopend is not None:
            lopend.append(regel)
        i += 1
    for artikel, tekst in uit:
        artikel.tekst = "\n\n".join(tekst)
    return [a for a, _ in uit if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None, hervorming: str | None = None) -> Geparseerd:
    regels = alineas(data.decode("cp1252", errors="replace"))
    lijst = artikelen(regels)
    regels = [r.lstrip(GECENTREERD + " ") for r in regels]
    if not lijst:
        raise RuntimeError(f"Orden Jurídico {wet_id}: geen artikelen gevonden")
    stand = versie(regels) + (f"; lijst: hervorming {hervorming}" if hervorming else "")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=stand,
                      bron_url=f"{BASIS}{wet_id}.html", artikelen=lijst, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None, hervorming: str | None = None) -> Geparseerd:
    if not _ID.fullmatch(wet_id):
        raise ValueError(f"ongeldig id {wet_id!r}")
    with client(timeout=180.0) as c:
        r = c.get(f"{BASIS}{wet_id}.html")
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel, hervorming=hervorming)
