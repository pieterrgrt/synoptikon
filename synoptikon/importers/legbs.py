"""BS: Bahamas Laws Online (laws.bahamas.gov.bs, Office of the Attorney General), herziene wetten als pdf.

Id = `<letter>-<jaar>-<nr>` (`S-1904-0037`): de beginletter van de titel en het wetnummer in het pdf-pad. De
alfabetische lijst (een openbaar formulier, POST per letter) wijst de huidige pdf aan. De inhoudsopgave
(`ARRANGEMENT OF SECTIONS`) geeft per section het nummer en de kop. In de tekst zelf staan de koppen als
kantlijnnoten in een kleinere letter (8 punt, de wettekst 12): wat kleiner is dan 9,5 punt valt weg. Gecentreerde
tussenkopjes vlak voor een section of Part vallen ook weg. Parts vormen het pad.

robots.txt sluit alleen systeemmappen van de site uit. De auteursrechtpagina staat alleen niet-commercieel
informatief gebruik toe, juist weergegeven en met vermelding van bron en auteursrecht (nagelezen 23-12-2026).
"""
from __future__ import annotations

import html
import io
import re
import time

from . import Artikel, Geparseerd, pacleg_register
from pypdf import PdfReader

from .http import client
from .pdftekst import regels as pdf_regels

BASIS = "https://laws.bahamas.gov.bs"
LIJST = BASIS + "/cms/legislation/acts_only/by-alphabetical-order.html"
_SECTIE = re.compile(r"^(\d+[A-Z]?)\. *(\S.*)$")
_PART = re.compile(r"^PART ([IVXL]+[A-Z]?|\d+[A-Z]?)$")
_KOPREGEL = re.compile(
    r"^(?:–{5,}.*|.*STATUTE LAW OF THE BAHAMAS.*|\[?The next page is \d+[A-Z]?\W*"
    r"|.*\[CH\. ?\d+[A-Z]? ?– ?\d+[A-Z]?|CH\. ?\d+[A-Z]? ?– ?\d+[A-Z]?\].*)$")
_EINDE = re.compile(r"^(?:(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH) )?SCHEDULES?\b")


def _id(wet_id: str) -> tuple[str, str]:
    m = re.fullmatch(r"([A-Z])-(\d{4}-[0-9A-Z]{4,5})", wet_id)
    if not m:
        raise ValueError(f"ongeldig BS-id {wet_id!r} (verwacht bijv. S-1904-0037)")
    return m.group(1), m.group(2)


def _kaal(tekst: str) -> str:
    return "".join(tekst.split()).replace("-", "").rstrip(".").lower()


def _inhoud(regels: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """Secties (nummer, kop) en de tussenkopjes uit de inhoudsopgave."""
    secties: list[tuple[str, str]] = []
    kopjes: list[str] = []
    open_sectie = False
    begonnen = False
    for regel in regels:
        s = regel.strip()
        if not begonnen:
            begonnen = s == "ARRANGEMENT OF SECTIONS"
            continue
        if not s or s == "SECTION":
            continue
        if m := _SECTIE.match(s):
            secties.append((m.group(1), m.group(2)))
            open_sectie = not s.endswith(".")
        elif open_sectie and not _PART.match(s):
            secties[-1] = (secties[-1][0], f"{secties[-1][1]} {s}")
            open_sectie = not s.endswith(".")
        else:
            open_sectie = False
            kopjes.append(s)
    return [(n, k.rstrip(".")) for n, k in secties], kopjes


def _bladzijden(data: bytes) -> list[list[tuple[str, float]]]:
    """Per bladzijde de regels van de wettekst met hun beginpositie, zonder de kleine letter van de kantlijn."""
    uit = []
    for pagina in PdfReader(io.BytesIO(data)).pages:
        regels: list[tuple[str, float]] = []
        buffer: list[str] = []
        begin: list[float] = []

        def stuk(tekst, cm, tm, lettertype, grootte):
            klein = tekst.strip() and grootte * abs(tm[0] or 1) < 9.5
            for n, deel in enumerate(tekst.split("\n")):
                if n:
                    regels.append(("".join(buffer), begin[0] if begin else 0.0))
                    buffer.clear()
                    begin.clear()
                if deel and not klein:
                    buffer.append(deel)
                    if deel.strip() and not begin:
                        begin.append(tm[4])

        pagina.extract_text(visitor_text=stuk)
        regels.append(("".join(buffer), begin[0] if begin else 0.0))
        uit.append([(r.strip(), x) for r, x in regels if r.strip() and not _KOPREGEL.match(r.strip())])
    return uit


def _is_tussenkop(regel: str, inspringing: float) -> bool:
    return inspringing > 20 and regel[:1].isupper() and not regel.endswith((".", ";", ":", ",", "—", "–"))


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    paginas = pdf_regels(data)
    alles = [r.strip() for p in paginas for r in p if r.strip() and not _KOPREGEL.match(r.strip())]
    begin = next((i for i, r in enumerate(alles) if r.startswith(("[Commencement", "[Assent"))), None)
    if begin is None:
        raise RuntimeError(f"Bahamaanse wet {wet_id}: begin van de wettekst niet gevonden")
    secties, kopjes = _inhoud(alles[:begin])
    if not secties:
        raise RuntimeError(f"Bahamaanse wet {wet_id}: geen inhoudsopgave gevonden")
    regels: list[tuple[str, float]] = []  # (regel, inspringing ten opzichte van de linkermarge van de bladzijde)
    for bladzijde in _bladzijden(data):
        marge = min((x for _, x in bladzijde), default=0.0)
        regels += [(r, x - marge) for r, x in bladzijde]
    start = next((i for i, (r, _) in enumerate(regels) if r.startswith(("[Commencement", "[Assent"))), None)
    if start is None:
        raise RuntimeError(f"Bahamaanse wet {wet_id}: begin van de wettekst niet gevonden")
    regels = regels[start + 1:]
    jaren = [j for p in paginas for r in p for j in re.findall(r"(?:LRO \d+/|Original Service )(\d{4})", r)]

    artikelen: list[Artikel] = []
    pad: str | None = None
    huidig: dict | None = None
    volgende, i = 0, 0

    kopteksten = {_kaal(k) for k in kopjes}
    alle_kopjes = "".join(_kaal(k) for k in kopjes)
    open_koppen: list[str] = []  # mogelijke tussenkopjes: pas weg als er een section of Part op volgt

    def voeg_toe(s: str) -> None:
        if huidig is None:
            return
        vorige = huidig["regels"]
        if vorige[-1].endswith("-") and vorige[-1][-2:-1].isalpha() and s[0].islower():
            vorige[-1] = vorige[-1][:-1] + s
        elif s.startswith("(") or vorige[-1].endswith((".", ";", ":", "—", "–")):
            vorige.append(s)
        else:
            vorige[-1] += " " + s

    def sluit() -> None:
        nonlocal huidig
        if huidig:
            artikelen.append(Artikel(nummer=huidig["nr"], tekst="\n\n".join(huidig["regels"]) or "(repealed)",
                                     opschrift=huidig["kop"], pad=huidig["pad"]))
        huidig = None

    while i < len(regels):
        s, inspringing = regels[i]
        i += 1
        if _PART.match(s):
            open_koppen.clear()
            sluit()
            naam = []
            while i < len(regels) and regels[i][0].isupper() and not _PART.match(regels[i][0]):
                naam.append(regels[i][0])
                i += 1
            pad = f"{s} — {' '.join(naam)}" if naam else s
            continue
        if m := _SECTIE.match(s):
            n = next((n for n in range(volgende, min(volgende + 4, len(secties))) if secties[n][0] == m.group(1)), None)
            if n is not None:
                open_koppen.clear()
                sluit()
                huidig = {"nr": secties[n][0], "kop": secties[n][1], "regels": [m.group(2)], "pad": pad}
                volgende = n + 1
                continue
        if volgende == len(secties) and _EINDE.match(s):
            break
        kaal = _kaal(s)
        uit_inhoud = not s.endswith(".") and (kaal in kopteksten or (len(kaal) > 25 and kaal in alle_kopjes))
        if uit_inhoud or _is_tussenkop(s, inspringing):
            open_koppen.append(s)
            continue
        for kop in open_koppen:  # toch geen tussenkop: gewone tekst
            voeg_toe(kop)
        open_koppen.clear()
        voeg_toe(s)
    sluit()
    if len(artikelen) < 0.9 * len(secties):
        raise RuntimeError(f"Bahamaanse wet {wet_id}: {len(artikelen)} van {len(secties)} sections uit de inhoudsopgave gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or f"Bahamas {wet_id}", versie=f"{max(jaren, default=wet_id[2:6])}-01-01",
                      bron_url=bron_url or LIJST, artikelen=artikelen, ruw=data, ruw_extensie="pdf")


def huidige_pdf(lijst: str, wet_id: str) -> str:
    _, nummer = _id(wet_id)
    m = re.search(rf'href="(/cms/images/LEGISLATION/PRINCIPAL/\d{{4}}/{nummer}/{nummer}[^"]*\.pdf)"', lijst)
    if not m:
        raise RuntimeError(f"Bahamaanse wet {wet_id}: niet in de alfabetische lijst")
    return BASIS + html.unescape(m.group(1))


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    letter, _ = _id(wet_id)
    with client(timeout=180.0) as c:
        if not (url := pacleg_register.PDF.get(wet_id)):  # de nachtronde kent de pdf al uit de lijst
            r = c.post(LIJST, data={"submit4": letter}, follow_redirects=True)
            r.raise_for_status()
            url = huidige_pdf(r.text, wet_id)
            time.sleep(3)
        d = c.get(url, follow_redirects=True)
        d.raise_for_status()
    return parse(d.content, wet_id, url, titel)
