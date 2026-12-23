"""Wetten die als pdf met tekstlaag op een officiële site staan (#315).

Eén importer voor meerdere landen: de pdf-adressen staan in ``BRONNEN``, de
artikelkoppen verschillen alleen in het woord (Artículo, Artigo, Article). Een
nieuw land is een regel in ``BRONNEN`` plus registerregels.

Een kop telt alleen als het nummer op het vorige volgt (met hooguit een kleine
sprong): zo worden verwijzingen aan het begin van een regel en de inhoudsopgave
niet voor artikelen gehouden.
"""
from __future__ import annotations

import re

from . import Artikel, Geparseerd, pdftekst
from .http import client

# id -> (pdf-adres, versie zoals de bron of de tekst die noemt)
BRONNEN: dict[str, tuple[str, str]] = {
    "hn-constitucion": ("https://www.tsc.gob.hn/web/leyes/Constitucion_de_la_republica.pdf",
                        "tekst van 1982 met hervormingen tot 2004"),
    "hn-familia": ("https://www.tsc.gob.hn/web/leyes/codigo_de_familia.pdf", "gepubliceerde tekst (TSC-bibliotheek)"),
    "hn-procesal-civil": ("https://www.tsc.gob.hn/web/leyes/Codigo_Procesal%20Civil_.pdf", "gepubliceerde tekst (TSC-bibliotheek)"),
    "hn-trabajo": ("https://www.tsc.gob.hn/web/leyes/codigo_de_trabajo.pdf", "gepubliceerde tekst (TSC-bibliotheek)"),
    "hn-tributario": ("https://www.tsc.gob.hn/web/leyes/Decreto_No_170_2016_Codigo_Tributario.pdf", "Decreto 170-2016"),
    "tl-constituicao": ("https://www.mj.gov.tl/jornal/public/docs/ConstituicaoRDTL_Portugues.pdf", "tekst van 2002"),
    "tl-processo-civil": ("https://www.mj.gov.tl/jornal/files/Codigo_de_Processo_Civil.pdf", "gepubliceerde tekst (Jornal da República)"),
    "tl-civil": ("https://www.mj.gov.tl/jornal/files/Codigo_Civil.pdf", "Lei n.º 10/2011"),
}

# Kop van een artikel aan het begin van een regel. Alleen met hoofdletter: in lopende tekst
# staat "artículo 5" in kleine letters.
_KOP = re.compile(
    r"^\s*(?:ART[ÍI]CULO|Art[íi]culo|ARTIGO|Artigos?|ARTICLE|Article)\s+(\d{1,6})(?!\d)"
    r"(\s*(?:bis|ter|quater|BIS|TER)\b|-[A-Z]\b)?\s*(.*)$"
)
# Voetnootteken dat de pdf aan het nummer plakt: "ARTICULO 51.5 Para …".
_VOETTEKEN = re.compile(r"^\s*[.º°o]{0,2}\d{0,2}(?=\s|$)")
_NIVEAU = re.compile(r"^\s*(PARTE|LIBRO|LIVRO|LIVRE|T[ÍI]TULO|TITRE|SUBT[ÍI]TULO|CAP[ÍI]TULO|CHAPITRE|SEC[CÇ][IÃ]?[ÓO]?N?|SECÇÃO|SECCIÓN|SECTION)"
                     r"\s+([IVXLC\d]+|PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|PRELIMINAR|GERAL|[ÚU]NICO)\b\.?\s*(.*)$")
_RANG = {"PARTE": -1, "LIBRO": 0, "LIVRO": 0, "LIVRE": 0, "TITULO": 1, "TÍTULO": 1, "TITRE": 1, "SUBTITULO": 2, "SUBTÍTULO": 2,
         "CAPITULO": 3, "CAPÍTULO": 3, "CHAPITRE": 3}
_PAGINA = re.compile(r"^\s*(?:-\s*)?\d{1,4}(?:\s*-)?\s*$")
_VOETNOOT = re.compile(r"^\s*\d{1,3}(?:/\d{1,3})*\s+(?:Los?|El|Las?)\s+Art[íi]culos?\b")


def _haal(url: str) -> bytes:
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


# HN, Código de Familia: voetnoten staan onderaan als los nummer plus "Artículo 39. Reformado mediante …".
_VOETNOOT_ARTIKEL = re.compile(r"^\s*Art[íi]culo\s+\d+\.\s*(?:Reformado|Derogado|Adicionado|Interpretado)\s+(?:mediante|expresamente)")
_VOETNOTEN_PER_ARTIKEL = {"hn-familia"}


def _regels(paginas: list[list[str]], voetnoot_artikel: bool = False) -> list[str]:
    """Alle regels achter elkaar, zonder paginanummers, terugkerende kopregels en voetnoten."""
    tellen: dict[str, int] = {}
    for pagina in paginas:
        for regel in {r.strip() for r in pagina if r.strip()}:
            tellen[regel] = tellen.get(regel, 0) + 1
    drempel = max(5, len(paginas) // 3)
    uit: list[str] = []
    for pagina in paginas:
        for i, regel in enumerate(pagina):
            kaal = regel.strip()
            if voetnoot_artikel and _PAGINA.match(regel) and _VOETNOOT_ARTIKEL.match(next(
                    (v for v in pagina[i + 1:] if v.strip()), "")):
                break
            if _VOETNOOT.match(regel):
                break  # de rest van de pagina is het voetnootblok
            if _PAGINA.match(regel) or (tellen.get(kaal, 0) > drempel and not _KOP.match(regel) and not _NIVEAU.match(regel)):
                continue
            uit.append(kaal)
    return uit


def _tekst(regels: list[str]) -> str:
    """Alinea's: een lege regel of een genummerd onderdeel begint een nieuwe."""
    alineas: list[str] = []
    nieuw = True
    for regel in regels:
        if not regel:
            nieuw = True
            continue
        if nieuw or re.match(r"^(?:\d{1,2}[).]|\d{1,2}\s*[-–—]|[a-z]\))\s", regel):
            alineas.append(regel)
        elif alineas[-1].endswith("-") and regel[:1].islower():
            alineas[-1] = alineas[-1][:-1] + regel
        else:
            alineas[-1] += " " + regel
        nieuw = False
    return "\n\n".join(re.sub(r"[ \t]{2,}", " ", a) for a in alineas)


def _opschrift_en_rest(rest: str, volgende: list[str]) -> tuple[str | None, str, int]:
    """(opschrift, eerste tekst, aantal verbruikte vervolgregels) na het nummer van een kop.

    TSC (HN) zet het opschrift in hoofdletters achter het nummer; de Portugese wetboeken zetten
    het tussen haakjes op de volgende regel.
    """
    rest = _VOETTEKEN.sub("", rest).lstrip(" .-–—:")
    if rest and rest == rest.upper() and any(t.isalpha() for t in rest):
        woorden, n = rest, 0
        while n < len(volgende) and volgende[n] and volgende[n] == volgende[n].upper() and not _KOP.match(volgende[n]):
            woorden += " " + volgende[n]
            n += 1
        return woorden.strip(" .-"), "", n
    # Opschrift in hoofdletters met de tekst er op dezelfde regel achter, soms over twee regels.
    for n in range(3):
        samen = " ".join([rest, *volgende[:n]])
        kop = re.match(r"^([A-ZÁÉÍÓÚÑÜ][A-ZÁÉÍÓÚÑÜ ,;]{5,})\.\s*(.*)$", samen)
        if kop:
            return kop.group(1).strip(), kop.group(2), n
    if not rest:
        start = next((n for n, v in enumerate(volgende) if v), None)
        # Portugees wetboek: een korte regel zonder punt vóór "1." is het opschrift.
        if start is not None and start + 1 < len(volgende) and len(volgende[start]) < 90 \
                and volgende[start][-1] not in ".:;,(" and re.match(r"^1\s*[.\-–—]", volgende[start + 1]) \
                and not volgende[start].startswith("("):
            return volgende[start], "", start + 1
        if start is not None and volgende[start].startswith("("):
            for n in range(start + 1, start + 4):
                samen = " ".join(v for v in volgende[start:n] if v)
                if samen.endswith(")"):
                    return samen[1:-1].strip(), "", n
    return None, rest, 0


def artikelen(regels: list[str], sprong: int = 10) -> list[Artikel]:
    """De artikelen in volgorde. Staat een wetboek na een inhoudsopgave of promulgatiewet die ook
    'Artigo 1' telt, dan wint de langste reeks."""
    reeksen: list[list[tuple[Artikel, list[str]]]] = [[]]
    niveaus: dict[int, str] = {}
    vorige: tuple[int, str] | None = None
    lopend: list[str] | None = None
    i = 0
    while i < len(regels):
        regel = regels[i]
        kop = _KOP.match(regel)
        # Een verwijzing die toevallig vooraan de regel staat ("Artigo 1006º;", "artikel 5 de …") is geen kop.
        if kop and not re.match(r"^\s*[.º°]{0,2}\s*[;,)a-z]", kop.group(3)):
            nummer, achter = int(kop.group(1)), (kop.group(2) or "").strip().lower().lstrip("-")
            if nummer == 1 and not achter and vorige and vorige[0] > 1:
                reeksen.append([])
                vorige = None
            if vorige and nummer > vorige[0] + sprong:  # voetnootcijfer aan het nummer: "Artículo 395" is 39
                nummer = next((nummer // m for m in (10, 100, 1000) if vorige[0] < nummer // m <= vorige[0] + 2), nummer)
            volgt = (vorige is None and nummer == 1) or (vorige is not None and (
                vorige[0] < nummer <= vorige[0] + sprong or (nummer == vorige[0] and achter and achter != vorige[1])))
            if volgt:
                opschrift, eerste, n = _opschrift_en_rest(kop.group(3), regels[i + 1:i + 7])
                pad = " › ".join(niveaus[r] for r in sorted(niveaus)) or None
                lopend = [eerste] if eerste else []
                label = f"{nummer} {achter}".strip()
                reeksen[-1].append((Artikel(nummer=label, opschrift=opschrift, tekst="", pad=pad), lopend))
                vorige = (nummer, achter)
                i += 1 + n
                continue
        niveau = _NIVEAU.match(regel)
        if niveau:
            rang = _RANG.get(niveau.group(1).upper(), 4)
            naam = f"{niveau.group(1)} {niveau.group(2)}"
            titel = niveau.group(3).strip(" .-–")
            j = i + 1
            while j < len(regels) and not regels[j]:
                j += 1
            if not titel and j < len(regels) and regels[j] == regels[j].upper() and not _KOP.match(regels[j]) \
                    and not _NIVEAU.match(regels[j]):
                titel, i = regels[j], j
            for r in [r for r in niveaus if r >= rang]:
                del niveaus[r]
            niveaus[rang] = f"{naam} {titel}".strip()
            lopend = None
        elif lopend is not None:
            lopend.append(regel)
        i += 1
    # Een inhoudsopgave telt net zoveel artikelen als het wetboek; de meeste tekst wint.
    beste = max(reeksen, key=lambda reeks: sum(len(r) for _, tekstregels in reeks for r in tekstregels))
    uit = []
    for artikel, tekstregels in beste:
        artikel.tekst = _tekst(tekstregels) or (artikel.opschrift or "")
        if artikel.tekst:
            uit.append(artikel)
    return uit


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    url, versie = BRONNEN[wet_id]
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=versie,
        bron_url=url,
        artikelen=artikelen(_regels(pdftekst.regels(data), wet_id in _VOETNOTEN_PER_ARTIKEL)),
        ruw=data,
        ruw_extensie="pdf",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    return parse(_haal(BRONNEN[wet_id][0]), wet_id, titel=titel)
