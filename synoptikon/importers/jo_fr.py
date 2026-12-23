"""Franstalige wetteksten als pdf met tekstlaag van een overheidssite (#314).

Eén importer voor Guinee, Mali, Congo, de Comoren en Algerije; de pdf-adressen staan in ``BRONNEN``. Anders dan
`pdfwet` (waarvan we de paginaopschoning en de
koppen van boeken en hoofdstukken gebruiken) herkent hij ook "ART. 1", "Article 1er",
"Art.1.-" en de Franse nummering "111-4", en leest hij pagina's met twee kolommen kolom voor kolom.
robots.txt van journal-officiel.sgg.gov.gn, sgg-mali.ml, sgg.cg en justice.gouv.km laat de pdf's toe; joradp.dz heeft
geen robots.txt (23-12-2026).
"""
from __future__ import annotations

import io
import re

from pypdf import PdfReader

from . import Artikel, Geparseerd, pdftekst
from .http import client
from .pdfwet import Koppeltekens, _regels, _tekst

_GN = "https://journal-officiel.sgg.gov.gn/codes/"
_ML = "https://sgg-mali.ml/codes/"
_KM = "https://justice.gouv.km/wp-content/uploads/2025/03/"
# id -> (pdf-adres, versie: jaar van de laatste herziening in de bron, twee kolommen)
BRONNEN: dict[str, tuple[str, str, bool]] = {
    "gn-civil": (_GN + "guinee-code-2019-civil.pdf", "2019", True),
    "gn-penal": (_GN + "guinee-code-2016-penal.pdf", "2016", False),
    "gn-procedure-penale": (_GN + "guinee-code-2016-procedure-penale.pdf", "2016", False),
    "ml-obligations": (_ML + "mali-code-1987-des-obligations.pdf", "1987", False),
    "ml-famille": (_ML + "mali-code-2011-personnes-famille-2.pdf", "2011", False),
    "ml-penal": (_ML + "codepenal.pdf", "2024", False),
    "ml-procedure-penale": (_ML + "codeprocedurepenale.pdf", "2024-12-13", True),
    "ml-procedure-civile": (_ML + "mali-code-1999-procedure-civile-maj-2009.pdf", "2009", False),
    "cg-constitution": ("https://sgg.cg/JO/2015/congo-jo-2015-08-sp.pdf", "2015", False),
    "km-civil": (_KM + "comores-code-civil-1974.pdf", "1974", False),
    "km-procedure-penale": (_KM + "loi-du-22-decembre-2014-portant-code-de-procedure-penale.pdf", "2014-12-22", False),
    "dz-constitution": ("https://www.joradp.dz/FTP/jo-francais/2020/F2020082.pdf", "2020-12-30", False),
}
# Het Comorese Code civil is een keuze uit het Franse: de nummering springt van 16 naar 102 en van 138 naar 516.
_SPRONG = {"km-civil": 500}

# ARTTICLE (art. 195) en ARTILE (art. 719) zijn tikfouten in de Comorese strafvordering.
_KOP = re.compile(r"^\s*(?:ARTICLE|ARTTICLE|ARTILE|Articles?(?!\s+\d+[\d -]*\s+(?:et|à)\b)|Articule|ART\.?(?![A-Za-z])|Art\.?(?![a-z]))\s*(?::\s*)?"
                  r"(1\s?er\b|[Pp]remier\b|PREMIER\b|\d{1,4}(?:\s?-\s?\d{1,3})?)"
                  r"(\s*(?:bis|ter|quater|BIS|TER)\b)?\s*(.*)$")
# Wat na het nummer een verwijzing is en geen kop: "Article 5 de la loi", "Art. 12, alinéa 2".
_VERWIJZING = re.compile(r"^\s*(?:[;,)]|(?:de|du|des|à|et|ou|ci|est|sont)\b)")
_NIVEAU = re.compile(r"^\s*(LIVRE|Livre|TITRE|Titre|SOUS-TITRE|Sous-titre|CHAPITRE|Chapitre|SECTION|Section|"
                     r"SOUS[- ]SECTION(?=\s*\d)|Sous[- ]section(?=\s*\d)|SOUS[- ]SECTION|Sous[- ]section|SOUS TITRE|PARAGRAPHE|Paragraphe|SOUS[- ]PARAGRAPHE|Sous[- ]paragraphe|§(?=\s*\d))\s*(?:(?<![A-Za-z])|(?=\d))(?::\s*)?"
                     r"(PREMIER|PREMIERE|PREMIÈRE|Premier|Première|premier|première|PRELIMINAIRE|Préliminaire|[IVXL]+|\d+)(?:ER|er)?\b"
                     r"\s*[:\-–.]?\s*(.*)$")
_RANG = {"LIVRE": 0, "TITRE": 1, "SOUS-TITRE": 2, "CHAPITRE": 3, "SECTION": 4, "SOUS-SECTION": 5, "PARAGRAPHE": 6, "SOUS-PARAGRAPHE": 7, "§": 8}
# Kop- en voetregels die per pagina verschillen en daarom niet als herhaling opvallen.
_PAGINAKOP = re.compile(r"^[\s\d]*(?:Décembre \d{4})?\s*JOURNAL OFFICIEL DE LA REPUBLIQUE DU MALI[\s\d]*(?:Décembre \d{4})?\s*"
                       r"|^\s*(?:Page\s*\d+(?:\s*sur\s*\d+)?|JO\s+Spécial\b.*JOURNAL OFFICIEL.*?\d+\s*$"
                       r"|^[\s\d]*Journal officiel de la République du Congo\s*(?:(?:De \w+ \d{4}|Edition spéciale.*?)[\s\d]*)?$"
                       r"|^\s*Code civil\s+\d+/\d+\s*$"
                       r"|.*JOURNAL OFFICIEL DE LA REPUBLIQUE ALGERIENNE.*"
                       r"|.*(?:Joumada El Oula 1442|30 décembre 2020)\s*\d{0,2}\s*$)")
# Ondertekening na het slotartikel, of de inhoudsopgave achterin.
_SLOT = re.compile(r"^(?:Le |La )?(?:Fait à\b|(?:A |À )?(?:Bamako|Conakry|Koulouba), le\b|T?ABLE DES MATI[EÈ]RES|"
                   r"Délibérée et adoptée|Imprimé dans les ateliers|Imprimerie Officielle)")
# De ondertekenaar. Alleen als de regel niets anders bevat en de zin ervoor af is: in de artikelen begint een
# afgebroken regel heel vaak met "Président de la République".
_ONDERTEKENAAR = re.compile(r"^(?:Le )?Président (?:de la (?:République|Transition)|du (?:Comité|Conseil))"
                            r"(?:, Chef de l['’]Etat)?\s*,?$")
# Achterin de Algerijnse grondwet: de Franse vertaling van de twee eden die in de artikelen in het Arabisch staan.
_EEDVERTALING = re.compile(r"^Traduction des termes du serment prévu à l['’]article (\d+)")
# Een kop zonder "Chapitre" ervoor, helemaal in kapitalen ("LE HAUT CONSEIL DE SECURITE"); alleen in de Algerijnse.
_TUSSENKOP = re.compile(r"^[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-ÞŒ '’,\-]{5,}$")
# Dezelfde kop in gewone letters, tussen een afgeronde zin en het volgende artikel ("De la Haute Cour de l'Etat").
_TUSSENKOP_KLEIN = re.compile(r"^(?:De la|De l['’]|Du|Des)\s*[A-ZÀ-ÖØ-Þ][^.;:,]{3,80}$")
_ZIN_AF = re.compile(r"[.!»”:;—]$")
# De Algerijnse grondwet citeert de eed en de basmala in het Arabisch; pypdf maakt daar glyfnamen van.
_ARABISCH = re.compile(r"[\u0600-\u06ff]|u0[0-9a-f]{3}\.")
_ARABISCH_WEG = "[Arabische tekst niet overgenomen; zie de bron]"


# Een titel die hierop eindigt, loopt op de volgende regel door.
_LOOPT_DOOR = re.compile(r"(?:\b(?:de|du|des|la|le|les|et|à|au|aux|en|contre|par|pour|sur|ou|un|une)|[-,’'])$", re.I)


def _niveautitel(titel: str, volgende: list[str]) -> tuple[str, int]:
    """(titel, aantal verbruikte regels): zonder titel op de kopregel is het de eerstvolgende regel, met de
    hoofdletterregels daaronder; nooit een artikel of een volgende kop."""
    if titel:
        n = 0
        while _LOOPT_DOOR.search(titel) and n < len(volgende) and not volgende[n]:
            n += 1
        while n < len(volgende) and volgende[n] and not (_KOP.match(volgende[n]) or _NIVEAU.match(volgende[n])) and (
                _LOOPT_DOOR.search(titel) or (titel == titel.upper() and volgende[n] == volgende[n].upper()
                                              and any(c.isalpha() for c in volgende[n]))):
            titel += f" {volgende[n]}"
            n += 1
        return titel.strip(" .:-–"), n
    blok: list[str] = []
    gebruikt = 0
    for n, regel in enumerate(volgende, 1):
        door = bool(blok) and bool(_LOOPT_DOOR.search(blok[-1]))
        if not regel and (not blok or door):
            continue
        if not regel or _KOP.match(regel) or _NIVEAU.match(regel) or (blok and not door and regel != regel.upper()):
            break
        blok.append(regel)
        gebruikt = n
    return " ".join(blok).strip(" .:-–"), gebruikt


def _sleutel(nummer: str) -> tuple[int, int]:
    hoofd, _, onder = nummer.partition("-")
    return int(hoofd), int(onder or 0)


def _schoon(paginas: list[list[str]]) -> list[list[str]]:
    uit = []
    for pagina in paginas:
        regels = [(r, _PAGINAKOP.sub("", r.replace("\t", " ").replace("\u2010", "-").replace("\uf6ba", "-"))) for r in pagina]
        regels = [(r, _ARABISCH_WEG if _ARABISCH.search(schoon) else schoon) for r, schoon in regels]
        # Een weggehaalde kopregel mag geen witregel achterlaten: die zou de alinea breken.
        behouden: list[str] = []
        for r, schoon in regels:
            # Eén melding per Arabisch blok.
            if (schoon or not r.strip()) and not (schoon == _ARABISCH_WEG and behouden[-1:] == [schoon]):
                behouden.append(schoon)
        uit.append(behouden)
    return uit


def _volgend_nummer(regels: list[str], vanaf: int) -> int | None:
    for regel in regels[vanaf:vanaf + 80]:
        if (kop := _KOP.match(regel)) and not _VERWIJZING.match(kop[3]) and kop[1].isdigit():
            return int(kop[1])
    return None


def artikelen(regels: list[str], sprong: int = 30, kapitaalkop: bool = False) -> list[Artikel]:
    """De artikelen in volgorde; een promulgatiewet die opnieuw bij 1 begint, telt als aparte reeks."""
    reeksen: list[list[tuple[Artikel, list[str]]]] = [[]]
    niveaus: dict[float, str] = {}
    vorige: tuple[tuple[int, int], str] | None = None
    lopend: list[str] | None = None
    i = 0
    while i < len(regels):
        regel = regels[i]
        kop = _KOP.match(regel)
        if eed := _EEDVERTALING.match(regel):
            lopend = next((t for a, t in reeksen[-1] if a.nummer == eed[1]), None)
            if lopend is not None:
                lopend += ["", regel]
            i += 1
            continue
        if kop and not _VERWIJZING.match(kop[3]):
            nummer = "1" if not kop[1][-1].isdigit() else re.sub(r"\s", "", kop[1])
            achter = (kop[2] or "").strip().lower()
            eerste_tekst = kop[3]
            # "Article 80 6:" en "Article 128 7": een spatie in het nummer.
            if (deel := re.match(r"^(\d)(?=\s*[:.])", eerste_tekst)) and vorige and "-" not in nummer \
                    and int(nummer + deel[1]) == vorige[0][0] + 1:
                nummer += deel[1]
                eerste_tekst = eerste_tekst[1:]
            sleutel = _sleutel(nummer)
            # De bron nummert soms twee keer hetzelfde ("138, 138, 140"): het tweede is het ontbrekende nummer.
            if vorige and not achter and "-" not in nummer and sleutel == vorige[0] \
                    and _volgend_nummer(regels, i + 1) == sleutel[0] + 2:
                nummer = str(sleutel[0] + 1)
                sleutel = _sleutel(nummer)
            if sleutel == (1, 0) and not achter and vorige and vorige[0] > (1, 0):
                reeksen.append([])
                vorige = None
            if vorige is None:
                volgt = sleutel[0] <= 3 or (sleutel[0] == 111 and sleutel[1] == 1)
            else:
                volgt = (vorige[0] < sleutel and sleutel[0] - vorige[0][0] <= (100 if sleutel[1] else sprong)) or \
                        (sleutel == vorige[0] and achter > vorige[1])
            if volgt:
                eerste = eerste_tekst.lstrip(" .:-–—")
                lopend = [eerste] if eerste else []
                pad = " › ".join(niveaus[r] for r in sorted(niveaus)) or None
                reeksen[-1].append((Artikel(nummer=f"{nummer} {achter}".strip(), tekst="", pad=pad), lopend))
                vorige = (sleutel, achter)
                i += 1
                continue
        niveau = None if re.search(r"\t\s*\d+$|\.{5,}", regel) else _NIVEAU.match(regel)  # inhoudsopgave
        # "… du Titre II du / Livre 1 …": een afgebroken verwijzing, geen kop.
        if niveau and lopend and _LOOPT_DOOR.search(next((r for r in reversed(lopend) if r), "")):
            niveau = None
        if niveau:
            woord, telwoord = niveau[1].upper(), niveau[2]
            rang = _RANG.get(woord.replace(" ", "-"), 4)
            titel, n = _niveautitel(niveau[3].strip(" .:-–"), regels[i + 1:i + 7])
            i += n
            for r in [r for r in niveaus if r >= rang]:
                del niveaus[r]
            niveaus[rang] = f"{niveau[1]} {telwoord} {titel}".strip()
            lopend = None
        elif "teneur suit" in regel:
            niveaus.clear()  # de koppen hierboven waren de inhoudsopgave of de promulgatie
            lopend = None
        elif lopend is not None:
            vorige_regel = next((r for r in reversed(lopend) if r), "")
            klein = kapitaalkop and _TUSSENKOP_KLEIN.match(regel) and _ZIN_AF.search(vorige_regel) \
                and _KOP.match(next((r for r in regels[i + 1:i + 4] if r), ""))
            if klein or (kapitaalkop and _TUSSENKOP.match(regel)) or _SLOT.match(regel) or (_ONDERTEKENAAR.match(regel) and (not vorige_regel or _ZIN_AF.search(vorige_regel))):
                lopend = None
            else:
                lopend.append(regel)
        i += 1
    beste = max(reeksen, key=lambda reeks: sum(len(r) for _, tekstregels in reeks for r in tekstregels))
    uit = []
    koppeltekens = Koppeltekens(regels)
    for artikel, tekstregels in beste:
        artikel.tekst = _tekst(tekstregels, koppeltekens)
        if artikel.tekst:
            uit.append(artikel)
    return uit


def _kolommen(data: bytes) -> list[list[str]]:
    """Per pagina eerst de linker en dan de rechter kolom, regel voor regel op hoogte; pypdf geeft ze anders
    door elkaar in de volgorde van de pdf."""
    paginas = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        midden = float(pagina.mediabox.width) * 0.49
        stukken: list[tuple[bool, float, float, str]] = []  # (rechts, -hoogte, x, tekst)

        def bezoek(tekst, cm, tm, font, size):
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            if tekst.strip("\n"):
                stukken.append((x >= midden, -y, x, tekst.replace("\n", "")))

        pagina.extract_text(visitor_text=bezoek)
        regels: list[str] = []
        vorige: tuple[bool, float] | None = None
        for rechts, y, _, tekst in sorted(stukken, key=lambda s: (s[0], round(s[1] / 3), s[2])):
            if vorige and vorige[0] == rechts and abs(y - vorige[1]) < 3:
                regels[-1] += tekst
            else:
                regels.append(tekst)
            vorige = (rechts, y)
        paginas.append([" ".join(r.split()) for r in regels])
    return paginas


def parse(data: bytes, wet_id: str, titel: str | None = None, paginas: list[list[str]] | None = None) -> Geparseerd:
    url, versie, twee = BRONNEN[wet_id]
    if paginas is None:
        paginas = _kolommen(data) if twee else pdftekst.regels(data)
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=url,
                      artikelen=artikelen(_regels(_schoon(paginas)), _SPRONG.get(wet_id, 30),
                                          wet_id == "dz-constitution"), ruw=data, ruw_extensie="pdf")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=300.0) as c:
        r = c.get(BRONNEN[wet_id][0])
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel)
