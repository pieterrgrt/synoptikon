"""TO: herziene wetten van Tonga (ago.gov.to, Current Revised Edition) als pdf.

Id = `TO-<letter>-<jaar>-<nr>` (`TO-C-1995-0014`): de beginletter van de titel en het wetnummer in het pdf-pad; de
alfabetische lijst (openbaar formulier, POST per letter) wijst de huidige pdf aan. Een section (in de grondwet: clause)
begint met zijn nummer en kop op de linkermarge, de tekst is ingesprongen. Lopende kopregels (10 punt), voetnoten en
voetnootcijfers (kleiner), de inhoudsopgave en de bijlagen vallen weg. Parts en divisions vormen het pad.

robots.txt sluit alleen systeemmappen uit (nagelezen 23-12-2026).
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

BASIS = "https://ago.gov.to"
LIJST = BASIS + "/cms/legislation/current-revised-edition/by-title.html"
_SECTIE = re.compile(r"^(\d+[A-Z]{0,2}) +([A-Z“\"(\[].*)$")
_NIVEAU = re.compile(r"^(PART|DIVISION|CHAPTER) +([IVXL]+|\d+)[A-Z]?\b")
_VERWIJST = re.compile(r"(?:\b(?:[Pp]aragraphs?|[Ss]ubparagraphs?|[Ss]ubsections?|[Ss]ections?|[Cc]lauses?|than|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|sixty|ninety)"
                       r"|\)(?:,| or| and| to))$")
_VERVALLEN = re.compile(r"^\d+[A-Z]*(?: ?[-–] ?\d+[A-Z]*)? +Repealed\b")
_EINDE = re.compile(r"^(?:SCHEDULE\b|SCHEDULES\b|ENDNOTES\b|Endnotes\b|LEGISLATION HISTORY\b)")


def _id(wet_id: str) -> tuple[str, str]:
    m = re.fullmatch(r"TO-([A-Z])-(\d{4}-[0-9A-Z]{4,5})", wet_id)
    if not m:
        raise ValueError(f"ongeldig id {wet_id!r} (verwacht bijv. TO-C-1995-0014)")
    return m.group(1), m.group(2)


def _bladzijden(data: bytes) -> list[list[tuple[str, float, float]]]:
    """Per bladzijde de regels als (tekst, beginpositie, grootste lettergrootte), zonder kleine letter."""
    uit = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        regels: list[tuple[str, float, float]] = []
        buffer: list[str] = []
        begin: list[float] = []
        grootte = [0.0]

        def sluit() -> None:
            tekst = " ".join("".join(buffer).split())
            if tekst:
                regels.append((tekst, begin[0] if begin else 0.0, grootte[0]))
            buffer.clear()
            begin.clear()
            grootte[0] = 0.0

        def stuk(tekst, cm, tm, lettertype, punt):
            echt = round(punt * abs(tm[0] or 1), 1)
            for n, deel in enumerate(tekst.split("\n")):
                if n:
                    sluit()
                if deel and not (deel.strip() and echt < 9.5):
                    buffer.append(deel)
                    if deel.strip():
                        grootte[0] = max(grootte[0], echt)
                        if not begin:
                            begin.append(tm[4])

        pagina.extract_text(visitor_text=stuk)
        sluit()
        uit.append(regels)
    return uit


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    regels: list[tuple[str, float]] = []  # (tekst, inspringing)
    jaren: list[str] = []
    for bladzijde in _bladzijden(data):
        jaren += [j for r, _, _ in bladzijde for j in re.findall(r"(\d{4}) Revised Edition", r)]
        if sum("......" in r for r, _, _ in bladzijde) >= 3:
            continue  # inhoudsopgave
        tekst = [(r, x) for r, x, g in bladzijde if 10.5 <= g <= 18]  # groter: sierletters in de kop
        marge = min((x for _, x in tekst), default=0.0)
        regels += [(r, x - marge) for r, x in tekst]

    artikelen: list[Artikel] = []
    pad: dict[str, str] = {}
    huidig: dict | None = None
    vorige_nr = 0

    def sluit() -> None:
        nonlocal huidig
        if huidig:
            artikelen.append(Artikel(nummer=huidig["nr"], tekst="\n\n".join(huidig["regels"]) or "(repealed)",
                                     opschrift=huidig["kop"], pad=huidig["pad"]))
        huidig = None

    i = 0
    while i < len(regels):
        r, inspringing = regels[i]
        i += 1
        if m := _NIVEAU.match(r):
            sluit()
            if m.group(1) != "DIVISION":
                pad.clear()
            pad[m.group(1)] = r
            continue
        if (m := _SECTIE.match(r)) and inspringing < 8 and 0 <= (nr := int(re.match(r"\d+", m.group(1)).group())) - vorige_nr <= 40:
            sluit()
            huidig = {"nr": m.group(1), "kop": m.group(2), "regels": [], "pad": " › ".join(pad.values()) or None}
            vorige_nr = nr
            continue
        if re.fullmatch(r"\(Sec\.? ?\d+[A-Z]?\)", r):
            continue  # verwijzing bij een bijlagekop
        if huidig and _VERVALLEN.match(r) and not _SECTIE.match(r):
            sluit()  # "161-171 Repealed"
            continue
        if artikelen and _EINDE.match(r):
            sluit()
            break
        if huidig is None or (r.isupper() and len(r) > 3):
            continue
        if not huidig["regels"] and (inspringing < 8 or r[:1].islower()):
            huidig["kop"] += " " + r  # kop over twee regels
            continue
        vorige = huidig["regels"]
        if not vorige or (r.startswith("(") and (not _VERWIJST.search(vorige[-1]) or re.match(r"\(\w+\) [A-Z]", r))) or vorige[-1].endswith((".", ";", ":", "—", "–")):
            vorige.append(r)
        else:
            vorige[-1] += " " + r
    sluit()
    if not artikelen:
        raise RuntimeError(f"wet {wet_id}: geen sections gevonden")
    versie = f"{max(jaren)}-01-01" if jaren else date.today().isoformat()
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=bron_url or LIJST,
                      artikelen=artikelen, ruw=data, ruw_extensie="pdf")


def huidige_pdf(lijst: str, wet_id: str) -> str:
    nummer = _id(wet_id)[1]
    paden = re.findall(rf'href="(/cms/images/LEGISLATION/PRINCIPAL/\d{{4}}/{nummer}/[^"]*?(?:_(\d+))?\.pdf)"', lijst)
    if not paden:
        raise RuntimeError(f"wet {wet_id}: niet in de alfabetische lijst")
    return BASIS + html.unescape(max(paden, key=lambda p: int(p[1] or 0))[0])


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    letter = _id(wet_id)[0]
    with client(timeout=180.0) as c:
        if not (url := pacleg_register.PDF.get(wet_id)):  # de nachtronde kent de pdf al uit de lijst
            r = c.post(LIJST, data={"submit4": letter}, follow_redirects=True)
            r.raise_for_status()
            url = huidige_pdf(r.text, wet_id)
            time.sleep(3)
        d = c.get(url.replace(" ", "%20"), follow_redirects=True)
        d.raise_for_status()
    return parse(d.content, wet_id, url, titel)
