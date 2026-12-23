"""Engelstalige wetten als pdf met tekstlaag (#313).

Eén importer voor common-law- en gemengde stelsels; de pdf-adressen staan in ``BRONNEN``. Twee vormen:
``sectie`` ("12. Short title", "24.(1) Subject to …") en ``artikel`` ("Article 12" op een eigen regel, de
Laws.Africa-opmaak). Een nieuw land is een paar regels in ``BRONNEN`` plus registerregels.

Een kop telt alleen als het nummer op het vorige volgt, en een wet die bij 1 opnieuw begint (inhoudsopgave,
bijlage) levert een tweede reeks op; de reeks met de meeste tekst wint.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import Artikel, Geparseerd, pdftekst
from .http import client


@dataclass(frozen=True)
class Bron:
    url: str
    versie: str  # zoals de bron of de tekst die noemt
    vorm: str = "sectie"
    sprong: int = 10  # grootste gat in de nummering (vervallen bepalingen)
    hoofdstuk_boven_deel: bool = False  # sommige grondwetten: CHAPTER › PART in plaats van andersom
    min_corps: float = 0  # kleiner gezette tekst (kantlijn) weglaten
    vanaf: int = 0  # eerste pagina (vanaf 0): tweetalige bladen met het Engels achterin


_MU = "https://mauritiusassembly.govmu.org/mauritiusassembly/wp-content/uploads/2023/03"
_SCJ = "https://www.judiciary.sc/wp-content/uploads/2026"
_TZ = "https://oagmis.oag.go.tz/portal/acts/revised"
_TZ_VERSIE = "herziene editie, gepubliceerd in 2025 (Office of the Attorney General)"
_SL = "https://sierra-leone.org/Laws"

BRONNEN: dict[str, Bron] = {
    # Mauritius (#313)
    "mu-companies": Bron("https://www.fscmauritius.org/media/0qnd4or5/companies-act-2001.pdf",
                         "geconsolideerde tekst van de FSC, met wijzigingen tot 2024"),
    "mu-data-protection": Bron(f"{_MU}/act2017.pdf", "Act 20 of 2017, zoals aangenomen"),
    "mu-workers-rights": Bron(f"{_MU}/act2019.pdf", "Act 20 of 2019, zoals aangenomen"),
    # Seychellen (#313)
    "sc-civil-code": Bron(f"{_SCJ}/07/civil-code-of-seychelles-act-2020.pdf",
                          "Act 1 of 2021, stand 4 januari 2021 (Laws.Africa); latere wijzigingen ontbreken", "artikel", 200),
    "sc-civil-procedure": Bron(f"{_SCJ}/08/seychelles-code-of-civil-procedure-1855-cap-213.pdf", "Cap. 213 (Laws.Africa)"),
    "sc-constitution": Bron(f"{_SCJ}/05/the-constitution-of-the-republic-of-seychelles-cap42.pdf",
                            "Cap. 42, bijgewerkt tot augustus 2018", hoofdstuk_boven_deel=True, min_corps=8.7),
    "sc-data-protection": Bron("https://www.gazette.sc/sites/default/files/2023-12/"
                               "Act%2024%20-%202023%20-%20Data%20Protection%20Act%202023.pdf", "Act 24 of 2023, zoals aangenomen"),
    # Tanzania (#313)
    "tz-contract": Bron(f"{_TZ}/448/download", _TZ_VERSIE, min_corps=10.5),
    "tz-companies": Bron(f"{_TZ}/316/download", _TZ_VERSIE, min_corps=10.5),
    "tz-sale-of-goods": Bron(f"{_TZ}/318/download", _TZ_VERSIE, min_corps=10.5),
    "tz-civil-procedure": Bron(f"{_TZ}/138/download", _TZ_VERSIE, min_corps=10.5),
    "tz-employment": Bron(f"{_TZ}/570/download", _TZ_VERSIE, min_corps=10.5),
    "tz-competition": Bron(f"{_TZ}/389/download", _TZ_VERSIE, min_corps=10.5),
    "tz-evidence": Bron(f"{_TZ}/111/download", _TZ_VERSIE, min_corps=10.5),
    "tz-penal-code": Bron(f"{_TZ}/121/download", _TZ_VERSIE, min_corps=10.5),
    # Sierra Leone (#313)
    "sl-constitution": Bron(f"{_SL}/constitution1991.pdf", "Act No. 6 of 1991, zoals aangenomen; latere wijzigingen ontbreken", min_corps=9),
    "sl-consumer": Bron(f"{_SL}/2020-07.pdf", "Act No. 7 of 2020, zoals aangenomen", min_corps=9),
    "sl-bankruptcy": Bron(f"{_SL}/2009-07.pdf", "Act No. 7 of 2009, zoals aangenomen", min_corps=9),
    # Ethiopië (#313)
    "et-commercial-code": Bron("https://justice.gov.et/wp-content/uploads/2025/02/%E1%8A%A0%E1%8B%8B%E1%8C%85-%E1%89%81%E1%8C%A5%E1%88%AD-1243-2013.pdf",
                               "Proclamation No. 1243/2021, Engelse tekst uit de Federal Negarit Gazette", "artikelkop", vanaf=790),
}

_KOPPEN = {
    "sectie": re.compile(r"^(\d{1,4}[A-Z]{0,2})\s?\.(?!\d)\s*(.*)$"),
    "artikel": re.compile(r"^Article (\d{1,4}[A-Z]{0,2})()$"),
    "artikelkop": re.compile(r"^Article\s*(\d{1,4}[A-Z]{0,2})\s?(?:[.:]|-{2,})\s*(.*)$"),
}
_NIVEAU = re.compile(r"^(BOOK|PART|CHAPTER|TITLE|SUB[- ]PART)\s+([IVXLC]+[A-Z]?|\d+[A-Z]?|ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN)\b"
                     r"\s*[-–—:]?\s*(.*)$")
_RANG = {"BOOK": 0, "PART": 1, "CHAPTER": 2, "TITLE": 3, "SUBPART": 4}
_BIJLAGE = re.compile(r"^(?:Passed by the National Assembly|I certify that this|Schedule(?:\s+\d+)?$)|^(?:(?:THE\s+)?(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH)\s+)?SCHEDULES?\b(?:\s+\d+)?\s*(?:$|[\[(-–—])")
_RUIS = re.compile(r"\.{5,}|^(?:-\s*)?\d{1,4}(?:\s*-)?$|^[ivxl]{1,6}$|^By Laws\.Africa|^[-_—]{5,}")
# de rest van een afgebroken opschrift: een korte regel zonder leesteken, met hoofdletters op de woorden
_KOPVERVOLG = re.compile(r"^(?!Article)(?=.{2,45}$)[A-Z][\w’'-]*(?: (?:of|on|in|to|the|and|or|a|an|by|for|its|with|[A-Z][\w’'-]*))*$")
# een nummer aan het begin van een regel hoort hier nog bij de zin ervoor: "sections 20, 21 and / 22."
_VERWIJZING = re.compile(r"(?:\b(?:and|sections?)|\d,)$")
_ALINEA = re.compile(r"^(?:\(\w{1,5}\)|[“\"])")


def _cijfer(nummer: str) -> tuple[int, str]:
    m = re.match(r"(\d+)([A-Z]*)", nummer)
    return int(m.group(1)), m.group(2)


def _regels(paginas: list[list[str]]) -> list[str]:
    """Alle regels achter elkaar, zonder paginanummers, inhoudsregels en terugkerende kop- en voetregels."""
    tellen: dict[str, int] = {}
    for pagina in paginas:
        rand = [r.strip() for r in pagina if r.strip()]
        for regel in {re.sub(r"\d+", "", r) for r in rand[:5] + rand[-2:]}:
            tellen[regel] = tellen.get(regel, 0) + 1
    drempel = max(3, len(paginas) // 4)
    uit: list[str] = []
    for pagina in paginas:
        vol = [i for i, r in enumerate(pagina) if r.strip()]
        rand = set(vol[:5] + vol[-2:])
        for i, regel in enumerate(pagina):
            kaal = " ".join(regel.split())
            if not kaal or _RUIS.search(kaal):
                continue
            if i in rand and tellen.get(re.sub(r"\d+", "", regel.strip()), 0) > drempel \
                    and not _KOPPEN["artikel"].match(kaal) and not re.match(r"^(?:\(|\d+[A-Z]*\.)", kaal):
                continue
            uit.append(kaal)
    return uit


def _tekst(regels: list[str]) -> str:
    alineas: list[str] = []
    for regel in regels:
        if not alineas or _ALINEA.match(regel):
            alineas.append(regel)
        elif alineas[-1].endswith("-") and regel[:1].islower():
            alineas[-1] += regel
        else:
            alineas[-1] += " " + regel
    return "\n\n".join(alineas)


def _zijkop(regels: list[str]) -> str | None:
    """Een los kopje dat vóór het volgende nummer staat: kort, zonder leesteken, na een afgesloten zin."""
    if len(regels) > 1 and len(regels[-1]) < 70 and regels[-1][:1].isupper() and regels[-1][-1].isalpha() \
            and regels[-2][-1] in ".:;]":
        return regels.pop()
    return None


def artikelen(regels: list[str], vorm: str = "sectie", sprong: int = 10,
              hoofdstuk_boven_deel: bool = False, zonder_kantlijn: bool = False) -> list[Artikel]:
    koppatroon = _KOPPEN[vorm]
    reeksen: list[list[tuple[str, str | None, list[str]]]] = [[]]
    niveaus: dict[int, str] = {}
    vers: set[float] = set()  # niveaus van na de laatste kop: die blijven bij een nieuwe reeks
    vorige: tuple[int, str] | None = None
    lopend: list[str] | None = None
    overslaan = 0
    for i, regel in enumerate(regels):
        if overslaan:  # al bij het opschrift genomen
            overslaan -= 1
            continue
        kop = koppatroon.match(regel)
        if kop and not (i and _VERWIJZING.search(regels[i - 1])):
            nummer = _cijfer(kop.group(1))
            if nummer == (1, "") and vorige and vorige[0] > 1:
                reeksen.append([])
                niveaus, vorige, lopend = {r: t for r, t in niveaus.items() if r in vers}, None, None
            if (vorige is None and nummer[0] == 1) or (vorige and vorige < nummer and nummer[0] <= vorige[0] + sprong):
                pad = " › ".join(niveaus[r] for r in sorted(niveaus)) or None
                rest = re.sub(r"^[–—-]+\s*(?=\()", "", kop.group(2).strip())  # "52.–(1)"
                volgende = regels[i + 1] if i + 1 < len(regels) else ""
                # "12. Short title" met de tekst op de volgende regel; anders begint de tekst op de kopregel.
                opschrift = _zijkop(lopend) if lopend else None
                if vorm == "artikelkop":  # "Article 106. Definition"
                    opschrift, rest = rest or None, ""
                    while opschrift and i + 1 + overslaan < len(regels) and _KOPVERVOLG.match(regels[i + 1 + overslaan]):
                        opschrift += " " + regels[i + 1 + overslaan]
                        overslaan += 1
                elif rest and len(rest) < 90 and rest[0].isupper() and rest[-1] not in ".,;:—–-" \
                        and re.match(r"^\(1\)" if zonder_kantlijn else r"^(?:\(1\)|[A-Z][a-z]*\s)", volgende):
                    # zonder kantlijn stonden de opschriften daar; dan is alleen vóór "(1)" een kopregel een opschrift
                    opschrift, rest = rest, ""
                lopend = [rest] if rest else []
                reeksen[-1].append((kop.group(1), opschrift, pad, lopend))
                vorige = nummer
                vers.clear()
                continue
        niveau = _NIVEAU.match(regel)
        if niveau:
            woord = niveau.group(1).replace("-", "").replace(" ", "")
            rang = 0.5 if hoofdstuk_boven_deel and woord == "CHAPTER" else _RANG[woord]
            titel = niveau.group(3).strip()
            volgende = regels[i + 1] if i + 1 < len(regels) else ""
            if not titel and volgende.isupper() and not _NIVEAU.match(volgende):
                titel = volgende
            for r in [r for r in niveaus if r >= rang]:
                del niveaus[r]
            niveaus[rang] = f"{niveau.group(1)} {niveau.group(2)} {titel.lstrip('-–— ')}".strip()
            vers.add(rang)
            lopend = None
        elif _BIJLAGE.match(regel):
            lopend = None
        elif lopend is not None:
            # Een kopje in hoofdletters tussen twee bepalingen hoort niet bij de tekst ervoor.
            if not (regel.isupper() and len(regel) > 3 and (not lopend or lopend[-1].endswith("."))):
                lopend.append(regel)
    beste = max(reeksen, key=lambda reeks: sum(len(r) for *_, tekst in reeks for r in tekst))
    uit = []
    for nummer, opschrift, pad, tekstregels in beste:
        tekst = _tekst(tekstregels) or opschrift
        if tekst:
            uit.append(Artikel(nummer=nummer, opschrift=opschrift, tekst=tekst, pad=pad))
    return uit


def _haal(url: str) -> bytes:
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    bron = BRONNEN[wet_id]
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id, versie=bron.versie, bron_url=bron.url,
        artikelen=artikelen(_regels(pdftekst.regels(data, min_corps=bron.min_corps)[bron.vanaf:]), bron.vorm, bron.sprong,
                           bron.hoofdstuk_boven_deel, zonder_kantlijn=bool(bron.min_corps)),
        ruw=data, ruw_extensie="pdf",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    return parse(_haal(BRONNEN[wet_id].url), wet_id, titel=titel)
