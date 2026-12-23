"""Zambia: wetten van de National Assembly (parliament.gov.zm) als pdf met tekstlaag (#318).

robots.txt: Crawl-delay 10, /sites/default/files niet uitgesloten (23-12-2026). De server stuurt het tussencertificaat
niet mee; dat staat als `certs/rapidssl_g5_2022.pem` in dit pakket en de keten wordt daarna gewoon gecontroleerd.

De teksten zijn zoals afgekondigd, niet geconsolideerd. De kantlijnkoppen staan in een kleinere letter dan de tekst en
vallen bij het uitlezen weg; daarom heeft een sectie alleen een opschrift als er een kop boven staat. De grondwet ontbreekt: de site heeft de
wijzigingswet van 2016 en de invoeringswet, geen geconsolideerde tekst.
Een sectie begint met "14." vooraan de regel en telt alleen als het nummer op het vorige volgt; de reeks met de meeste
tekst wint (inhoudsopgave en bijlagen tellen ook vanaf 1).
"""
from __future__ import annotations

import io
import re
import ssl
from pathlib import Path

from pypdf import PdfReader

from . import Artikel, Geparseerd
from .http import client

_B = "https://www.parliament.gov.zm/sites/default/files/documents"
BRONNEN: dict[str, tuple[str, str]] = {
    "zm-companies": (f"{_B}/acts/Companies%20Act%2C%202017.pdf",
                     "Act No. 10 of 2017 zoals afgekondigd (latere wijzigingen ontbreken)"),
    "zm-employment": (f"{_B}/acts/The%20Employment%20Code%20Act%20No.%203%20of%202019.pdf",
                      "Act No. 3 of 2019 zoals afgekondigd (latere wijzigingen ontbreken)"),
}
_TUSSENCERTIFICAAT = Path(__file__).parent / "certs" / "rapidssl_g5_2022.pem"
_SECTIE = re.compile(r"^(\d{1,3}[A-Z]?)\.\s*(\S.*)$")
_DEEL = re.compile(r"^(?:PART\s+[IVXL]+\b|Division\s+\d+\.\d+)")
_EINDE = re.compile(r"^(?:(?:FIRST|SECOND|THIRD|FOURTH|FIFTH)\s+)?SCHEDULES?\b")
_RUIS = re.compile(r"\[No\.|No\.\s*\d+\s+of\s+\d{4}|^GOVERNMENT OF ZAMBIA$|^ACT$|^Date of Assent|^\d{1,4}$|^(?:Constitution of Zambia|Companies|Employment Code)$")


def regels(data: bytes, kleinste: float = 10.0) -> list[str]:
    """De tekst zonder alles in een kleinere letter dan `kleinste` (de kantlijn)."""
    uit: list[str] = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        delen: list[str] = []

        def bezoek(tekst, cm, tm, font, grootte):
            if not tekst.strip() or grootte * abs(tm[0] or 1) * abs(cm[0] or 1) >= kleinste:
                delen.append(tekst)

        pagina.extract_text(visitor_text=bezoek)
        uit += "".join(delen).split("\n")
    return uit


def _zonder_kleinkapitaal(regel: str) -> str:
    """Kopjes in klein kapitaal komen als losse hoofdletters binnen ("PART I P P"); die vallen weg."""
    m = re.match(r"((?:PART\s+[IVXL]+|Division\s+\d+\.\d+)?)(.*)$", regel)
    rest = m[2].split()
    if rest and all(len(w) == 1 for w in rest):
        rest = []
    return " ".join([m[1], *rest]).strip()


def artikelen(tekst: list[str]) -> list[Artikel]:
    reeksen: list[list[tuple[Artikel, list[str]]]] = [[]]
    deel: str | None = None
    titel_open = False
    vorige = 0
    los: str | None = None  # een kop boven de sectie ("Election of President")
    for regel in (" ".join(r.split()) for r in tekst):
        if not regel or _RUIS.search(regel):
            continue
        if _EINDE.match(regel):
            vorige = 10_000
            continue
        if _DEEL.match(regel):
            deel, titel_open, los = _zonder_kleinkapitaal(regel), True, None
            continue
        if titel_open and regel.isupper():
            deel = f"{deel} {_zonder_kleinkapitaal(regel)}".strip()
            continue
        titel_open = False
        if (m := _SECTIE.match(regel)):
            n = int(re.match(r"\d+", m[1])[0])
            if n == 1 and vorige != 0:
                reeksen.append([])
                vorige = 0
            if vorige < n <= vorige + 3:
                lopend = reeksen[-1][-1][1] if reeksen[-1] else []
                if los and lopend and lopend[-1] == los:
                    lopend.pop()
                vorige = n
                reeksen[-1].append((Artikel(nummer=m[1], opschrift=los, tekst="", pad=deel), [m[2]]))
                los = None
                continue
        # een korte regel met hoofdletter na een volzin, zonder leesteken aan het eind, is de kop van de volgende sectie
        vorig = reeksen[-1][-1][1][-1] if reeksen[-1] and reeksen[-1][-1][1] else "."
        los = regel if len(regel) < 80 and regel[0].isupper() and regel[-1] not in ".,;:—-" and vorig.endswith(".") else None
        if reeksen[-1] and vorige < 10_000:
            alineas = reeksen[-1][-1][1]
            if re.match(r"^\(\w{1,5}\)|^[“\"]", regel) or alineas[-1].endswith((".", ";", ":", "—")):
                alineas.append(regel)
            else:
                alineas[-1] += " " + regel
    beste = max(reeksen, key=lambda reeks: sum(len(x) for _, t in reeks for x in t))
    for artikel, alineas in beste:
        artikel.tekst = "\n\n".join(alineas)
    return [a for a, _ in beste]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    url, versie = BRONNEN[wet_id]
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie, bron_url=url,
                      artikelen=artikelen(regels(data)), ruw=data, ruw_extensie="pdf")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    keten = ssl.create_default_context()
    keten.load_verify_locations(cafile=_TUSSENCERTIFICAAT)
    import httpx

    with client(timeout=180.0, transport=httpx.HTTPTransport(retries=0, verify=keten)) as c:
        r = c.get(BRONNEN[wet_id][0])
        r.raise_for_status()
        return parse(r.content, wet_id, titel=titel)
