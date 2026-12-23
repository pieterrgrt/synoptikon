"""Common-law-wetten als pdf met "5. …" aan het begin van een sectie (#312).

Twee stijlen: "5. Opschrift. Tekst" op één regel (Pakistan Code), of het opschrift op de regel erboven (Bhutan).
Alles vóór de aanhef (inhoudsopgave) valt weg, net als de voetnoten onderaan elke pagina. Begint de nummering
opnieuw, dan telt de reeks met de meeste tekst.
"""
from __future__ import annotations

import re
from collections import Counter

from . import Artikel, Geparseerd, pdftekst
from .http import client

# id -> (pdf-adres, versie, opschrift staat erboven)
BRONNEN: dict[str, tuple[str, str, bool]] = {
    "pk-constitution": ("https://pakistancode.gov.pk/pdffiles/administrator9d8e2ecc414c6d3371ac41114b61a2c4.pdf",
        "geldende tekst uit The Pakistan Code (onder herziening volgens de bron)", False),
    "pk-contract": ("https://pakistancode.gov.pk/pdffiles/administrator8332a6df32386960ac7d81a5cf7aade2.pdf",
        "geldende tekst uit The Pakistan Code (onder herziening volgens de bron)", False),
    "pk-sale": ("https://pakistancode.gov.pk/pdffiles/administrator03eadfb5474bfa7c9e45ab4558d5a926.pdf",
        "geldende tekst uit The Pakistan Code (onder herziening volgens de bron)", False),
    "pk-civil-procedure": ("https://pakistancode.gov.pk/pdffiles/administrator6598dabbad120033d4d42d717dcf9755.pdf",
        "geldende tekst uit The Pakistan Code (onder herziening volgens de bron)", False),
    "pk-companies": ("https://pakistancode.gov.pk/pdffiles/administrator89de324eeaa53c96ff701820d2e007e4.pdf",
        "geldende tekst uit The Pakistan Code (onder herziening volgens de bron)", False),
    "bt-contract": ("https://judiciary.gov.bt/storage/files/1/Contract%20Act%20of%20Bhutan%202013.pdf",
        "tekst van 2013", True),
    "bt-sale": ("https://judiciary.gov.bt/storage/files/1/Commercial_Sale_of_Goods_act_2001_Eng.pdf",
        "tekst van 2001", True),
    "bt-evidence": ("https://judiciary.gov.bt/storage/files/1/Evidence_Act_of_Bhutan_2005_Eng.pdf",
        "tekst van 2005", True),
    "bt-procedure": ("https://judiciary.gov.bt/storage/files/1/Civil-and-Criminal-Procedure-Code-of-Bhutan-2001English-version0.pdf",
        "tekst van 2001, zonder latere wijzigingswetten", True),
}
_AANHEF = re.compile(r"(?i)\b(?:enacted as follows|do(?:es)? hereby (?:adopt|enact)|ordain and establish|adopt, enact and give|be it enacted)")
_PAGINA = re.compile(r"^\s*(?:Page \d+ of \d+|\d{1,4})\s*$")
_VOET = re.compile(r"^\s*\d{1,2}\s*(?:Subs|Ins|Omitted|Added|Rep|The w|The o|Original|Now|See|For|Certain|This|Clause|Section|Article)\b|^\s*\d{1,2}Ss?\.")
_NIVEAU = re.compile(r"^\s*(PART|CHAPTER)\s+([IVXLC]+|\d+)(?:[-\s]?[A-Z])?\s*$", re.I)
# "1[ 2[90. Opschrift.—Tekst": haakjes en voetnootcijfers van wijzigingen staan ervoor; "1[185, …" is een tikfout in de bron
_KOP = re.compile(r"^\s*(?:(?:(?:\d{0,2}\[|\{)\s*)+(?=\d{1,4}(?:-?[A-Z]{1,3})?[.,])|(?=\d{1,4}(?:-?[A-Z]{1,3})?\.))"
                  r"(\d{1,4}(?:-?[A-Z]{1,3})?)[.,]\s+(.*)$")
# bijlagen, inhoudsopgave achterin of de ondertekening: daarna geen artikeltekst meer
_SLOT = re.compile(r"^\s*(?:\d{0,2}\[\s*)?(?:(?:THE )?(?:FIRST |SECOND |THIRD |FOURTH |FIFTH )?(?:SCHEDULES?|ANNEX(?:URE)?)\b[^a-z]*(?:\[Article.*)?"
                   r"|TABLE OF CONTENTS|Done at the \d+.*Session.*)$")
# tweetalige pdf (Bhutan): Tibetaans schrift en de glyfnamen die daarvan overblijven
_DZONGKHA = re.compile(r"[\u0f00-\u0fff]|/uni[0-9A-F]{4}|/RTSA|/BYA|/SPYA")
_SCHEIDING = re.compile(r"\.(?:\s*[—–―]+|_{2,}|\s+(?=[\d(“\"A-Z\[]))")


def _schoon(regels: list[str]) -> list[str]:
    uit: list[str] = []
    voet = False
    for regel in regels:
        if _PAGINA.match(regel):
            voet = False
        elif voet or _VOET.match(regel):
            voet = True
        elif regel.strip().strip("_") and not _DZONGKHA.search(regel):
            uit.append(" ".join(regel.split()))
    return uit


def _zonder_paginakoppen(paginas: list[list[str]]) -> list[str]:
    """Schoon elke pagina en haal lopende kop- en voetregels weg: bovenaan of onderaan, op minstens vier pagina's."""
    schoon = [_schoon(p) for p in paginas]

    def sleutel(regel: str) -> str:
        return " ".join(re.sub(r"\d+", " ", regel).split())

    def randen(p: list[str]) -> set[int]:
        return {i for i in (0, 1, len(p) - 2, len(p) - 1) if 0 <= i < len(p)}

    tellen = Counter(k for p in schoon for k in {sleutel(p[i]) for i in randen(p)})
    koppen = {k for k, n in tellen.items() if n >= 4 and len(k.split()) >= 3 and not k.endswith((".", ";", ":"))}
    return [r for p in schoon for i, r in enumerate(p) if not (i in randen(p) and sleutel(r) in koppen and not _KOP.match(r))]


def artikelen(regels: list[str], kop_erboven: bool = False) -> list[Artikel]:
    start = next((i for i, r in enumerate(regels) if _AANHEF.search(r)), -1)
    reeksen: list[list[tuple[Artikel, list[str]]]] = [[]]
    niveaus: dict[str, str] = {}
    open_niveau: str | None = None
    vorige = 0
    los = ""  # laatste regel die bij geen artikel hoort: het opschrift van artikel 1
    for regel in _schoon(regels[start + 1:]):
        uit = reeksen[-1]
        if _SLOT.match(regel) and uit:
            vorige = 10_000  # bijlagen: niets meer tot een nieuwe reeks
            continue
        if niveau := _NIVEAU.match(regel):
            open_niveau = niveau.group(1).upper()
            if open_niveau == "PART":
                niveaus.clear()
            niveaus[open_niveau] = regel
            continue
        if open_niveau and (regel.isupper() or (kop_erboven and niveaus[open_niveau].split()[-1].isalnum()
                                                and len(niveaus[open_niveau].split()) == 2 and not _KOP.match(regel))):
            niveaus[open_niveau] += " " + regel
            continue
        open_niveau = None
        kop = _KOP.match(regel)
        # Bhutan: een sectie met alleen onderdelen begint als "12.1 …", zonder eigen "12."
        if not kop and kop_erboven and (sub := re.match(r"^(\d{1,3})\.1\.?\s", regel)) and int(sub.group(1)) == vorige + 1:
            kop = re.match(r"^(\d+) (.*)$", f"{sub.group(1)} {regel}")
        n = int(re.match(r"\d+", kop.group(1)).group()) if kop else 0
        if kop and not vorige < n <= vorige + 3 and len(kop.group(1)) > 1 and kop.group(1)[1:].startswith(str(vorige + 1)):
            n, nummer = vorige + 1, kop.group(1)[1:]
        elif kop and vorige > 11 and not vorige <= n <= vorige + 12 and kop.group(1) == "11" and _SCHEIDING.search(kop.group(2)[:150]):
            n, nummer = 1, "1"  # "11. Titel": voetnootcijfer voor artikel 1, na de inhoudsopgave
        else:
            nummer = kop.group(1) if kop else ""
        if n == 1 and vorige > 1 and (kop_erboven or _SCHEIDING.search(kop.group(2)[:150])):
            reeksen.append([])
            uit, vorige = reeksen[-1], 0
        # oplopend; een grotere sprong (ingetrokken artikelen) alleen als er een opschrift met scheiding op de regel staat
        if kop and (vorige < n <= vorige + (3 if kop_erboven else 12) or (n == vorige and nummer[-1].isalpha())
                    or (not kop_erboven and vorige < n <= vorige + 60 and _SCHEIDING.search(kop.group(2)[:150]))):
            vorige = n
            opschrift = None
            if kop_erboven:
                laatste = uit[-1][1][-1] if uit else los
                if 0 < len(laatste) < 80 and laatste[:1].isupper() and laatste[-1] not in ".;:,—":
                    opschrift = uit[-1][1].pop() if uit else laatste
            uit.append((Artikel(nummer=nummer, opschrift=opschrift, tekst="",
                                pad=" › ".join(niveaus.values()) or None), [kop.group(2)]))
        elif uit and vorige < 10_000:
            tekst = uit[-1][1]
            if not tekst or re.match(r"^\d{0,2}\[?\(\w{1,5}\)|^(?:\d+\.\d+|Explanation|Illustration|Exception|Provided)", regel) \
                    or tekst[-1].endswith((".", ";", ":", "—")) or (kop_erboven and len(regel) < 80 and regel[:1].isupper()
                                                                   and regel[-1] not in ".;:,"):
                tekst.append(regel)
            else:
                tekst[-1] += " " + regel
        else:
            los = regel
    beste = max(reeksen, key=lambda reeks: sum(len(x) for _, t in reeks for x in t))
    for artikel, tekst in beste:
        samen = "\n\n".join(tekst)
        delen = [] if kop_erboven else _SCHEIDING.split(samen, maxsplit=1)
        if len(delen) == 2 and len(delen[0]) < 200 and "\n" not in delen[0]:
            artikel.opschrift, artikel.tekst = delen[0].strip(), delen[1].strip()
        else:
            artikel.tekst = samen
    return [a for a, _ in beste if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    url, versie, kop_erboven = BRONNEN[wet_id]
    # per pagina schonen: een voetnootblok loopt tot het einde van de pagina
    lijst = artikelen(_zonder_paginakoppen(pdftekst.regels(data)), kop_erboven)
    if not lijst:
        raise RuntimeError(f"{wet_id}: geen artikelen gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=url,
                      artikelen=lijst, ruw=data, ruw_extensie="pdf")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(BRONNEN[wet_id][0])
        r.raise_for_status()
        return parse(r.content, wet_id, titel=titel)
