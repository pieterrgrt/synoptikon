"""MH: Acts of the Nitijela (rmiparliament.org), de herziene wetten (MIRC) en de grondwet als pdf.

Id = `<jaar>-<nr>` (`1970-0032`): het wetnummer in het pdf-pad; de titellijst wijst de huidige versie aan. In de pdf
is de wettekst 12 punt (tabellen 10 punt), een section-kop 13 punt (`§405. Restraint of prohibited acts.`); de
inhoudsopgave (11 punt), de kop- en voetregel (op hoogte), voetnoten en alles na `NOTE 1:` vallen
weg, ook de preambule. Parts, divisions en (in de grondwet) articles vormen het pad;
in de grondwet tellen de sections per article en is het nummer `<article>.<section>`.

robots.txt sluit alleen systeemmappen en de zoekpagina's uit en noemt /cms/images/LEGISLATION/ uitdrukkelijk
toegestaan (nagelezen 23-12-2026).
"""
from __future__ import annotations

import html
import io
import re
import time
from datetime import date

from pypdf import PdfReader

from . import Artikel, Geparseerd, pacleg_register
from .http import client

BASIS = "https://rmiparliament.org"
LIJST = BASIS + "/cms/legislation/acts-of-nitijela/by-title.html"
_SECTIE = re.compile(r"^§ ?(\d+(?:\.\d+)?[A-Z]?)(?: ?\.)? *(.*)$")
_NIVEAU = re.compile(r"^(ARTICLE|PART|DIVISION|CHAPTER|SUBCHAPTER) *([IVXL]+|\d+[A-Z]?) *(?:[-–—:] *(.*))?$")
_VOET = re.compile(r"^(?:[lr] ?)?(?:Page ?\d+)?(?: ?[lr])?$")
# een regel die hierop eindigt, loopt door in een "(2)" aan het begin van de volgende: een verwijzing, geen nieuw lid
_VERWIJST = re.compile(r"(?:\b(?:[Pp]aragraphs?|[Ss]ubparagraphs?|[Ss]ubsections?|[Ss]ections?|[Cc]lauses?|than|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
                       r"|\)(?:,| or| and| to))$")
_EINDE = re.compile(r"^(?:SCHEDULE\b|LEGISLATIVE HISTORY\b|NOTE ?1? ?:)")
_ROMEINS = {"I": 1, "V": 5, "X": 10, "L": 50}


def _id(wet_id: str) -> str:
    if not re.fullmatch(r"\d{4}-[0-9A-Z]{4,5}", wet_id):
        raise ValueError(f"ongeldig MH-id {wet_id!r} (verwacht bijv. 1970-0032)")
    return wet_id


def _getal(romeins: str) -> int:
    waarden = [_ROMEINS[c] for c in romeins]
    return sum(-w if w < max(waarden[i:]) else w for i, w in enumerate(waarden))


def _regels(data: bytes) -> list[tuple[float, str]]:
    """Alle regels met de grootste lettergrootte die erin voorkomt, zonder kop- en voetregel."""
    uit: list[tuple[float, str]] = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        buffer: list[str] = []
        grootte = [0.0]

        def stuk(tekst, cm, tm, lettertype, punt):
            y = tm[5] * cm[3] + cm[5]
            if tekst.strip() and not 50 < y < 715:  # kopregel staat op 730, voetregel op 37
                tekst = "\n" * tekst.count("\n")
            for n, deel in enumerate(tekst.split("\n")):
                if n:
                    uit.append((grootte[0], "".join(buffer)))
                    buffer.clear()
                    grootte[0] = 0.0
                if deel:
                    buffer.append(deel)
                    if deel.strip():
                        grootte[0] = max(grootte[0], round(punt * abs(tm[0] or 1), 1))

        pagina.extract_text(visitor_text=stuk)
        uit.append((grootte[0], "".join(buffer)))
    return [(g, " ".join(r.split())) for g, r in uit if r.strip()]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    regels = [(g, r) for g, r in _regels(data) if (g >= 11.5 or 9.5 <= g < 10.5) and not _VOET.match(r)]
    artikelen: list[Artikel] = []
    pad: dict[str, str] = {}
    artikel = ""  # article van de grondwet
    huidig: dict | None = None

    def sluit() -> None:
        nonlocal huidig
        if huidig:
            artikelen.append(Artikel(nummer=huidig["nr"], tekst="\n\n".join(huidig["regels"]) or ("(reserved)" if "eserved" in huidig["kop"] else "(repealed)"),
                                     opschrift=huidig["kop"].rstrip(". ") or None, pad=huidig["pad"]))
        huidig = None

    i = 0
    while i < len(regels):
        punt, r = regels[i]
        i += 1
        if m := _NIVEAU.match(r):
            sluit()
            soort, nummer, naam = m.groups()
            if soort == "ARTICLE":
                artikel = str(_getal(nummer)) if nummer[0] in _ROMEINS else nummer
                pad.clear()
            elif soort == "PART":
                pad.pop("DIVISION", None)
            while i < len(regels) and regels[i][0] >= 12.5 and regels[i][1].isupper() and not _SECTIE.match(regels[i][1]) and not _NIVEAU.match(regels[i][1]):
                naam = f"{naam or ''} {regels[i][1]}".strip()
                i += 1
            pad[soort] = f"{soort} {nummer}" + (f" — {naam}" if naam else "")
        elif punt >= 12.5 and (m := _SECTIE.match(r)):
            sluit()
            kop = m.group(2)
            while i < len(regels) and regels[i][0] >= 12.5 and not _SECTIE.match(regels[i][1]) and not _NIVEAU.match(regels[i][1]):
                kop += " " + regels[i][1]
                i += 1
            nummer = f"{artikel}.{m.group(1)}" if artikel else m.group(1)
            huidig = {"nr": nummer, "kop": kop, "regels": [], "pad": " › ".join(pad.values()) or None}
        elif _EINDE.match(r):
            sluit()
        elif huidig:
            vorige = huidig["regels"]
            lid = r.startswith("(") and vorige and not _VERWIJST.search(vorige[-1])
            if punt < 11 or huidig.get("tabel") or not vorige or lid or vorige[-1].endswith((".", ";", ":", "—", "–")):
                vorige.append(r)
            elif vorige[-1].endswith("-") and vorige[-1][-2:-1].isalpha():
                vorige[-1] += r
            else:
                vorige[-1] += " " + r
            huidig["tabel"] = punt < 11
    sluit()
    if not artikelen:
        raise RuntimeError(f"Marshallese wet {wet_id}: geen sections gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or f"Marshall Islands {wet_id}", versie=date.today().isoformat(),
                      bron_url=bron_url or LIJST, artikelen=artikelen, ruw=data, ruw_extensie="pdf")


def huidige_pdf(lijst: str, wet_id: str) -> str:
    nummer = _id(wet_id)
    paden = re.findall(rf'href="(/cms/images/LEGISLATION/PRINCIPAL/\d{{4}}/{nummer}/{nummer}(?:_(\d+))?\.pdf)"', lijst)
    if not paden:
        raise RuntimeError(f"Marshallese wet {wet_id}: niet in de titellijst")
    return BASIS + html.unescape(max(paden, key=lambda p: int(p[1] or 0))[0])


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    wet_id = _id(wet_id)
    with client(timeout=180.0) as c:
        if not (url := pacleg_register.PDF.get(wet_id)):  # de nachtronde kent de pdf al uit de lijst
            r = c.get(LIJST, follow_redirects=True)
            r.raise_for_status()
            url = huidige_pdf(r.text, wet_id)
            time.sleep(3)
        d = c.get(url, follow_redirects=True)
        d.raise_for_status()
    return parse(d.content, wet_id, url, titel)
