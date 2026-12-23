"""BS: Bahamas Laws Online (laws.bahamas.gov.bs, Office of the Attorney General), herziene wetten als pdf.

Id = `<letter>-<jaar>-<nr>` (`S-1904-0037`): de beginletter van de titel en het wetnummer in het pdf-pad. De
alfabetische lijst (een openbaar formulier, POST per letter) wijst de huidige pdf aan. De inhoudsopgave
(`ARRANGEMENT OF SECTIONS`) geeft per section het nummer en de kop; in de tekst zelf staan de koppen als
kantlijnnoten onder aan elke bladzijde, die hier wegvallen. Parts vormen het pad.

robots.txt sluit alleen systeemmappen van de site uit. De auteursrechtpagina staat alleen niet-commercieel
informatief gebruik toe, juist weergegeven en met vermelding van bron en auteursrecht (nagelezen 23-12-2026).
"""
from __future__ import annotations

import html
import re
import time

from . import Artikel, Geparseerd
from .http import client
from .pdftekst import regels as pdf_regels

BASIS = "https://laws.bahamas.gov.bs"
LIJST = BASIS + "/cms/legislation/acts_only/by-alphabetical-order.html"
_SECTIE = re.compile(r"^(\d+[A-Z]?)\. *(\S.*)$")
_PART = re.compile(r"^PART ([IVXL]+[A-Z]?|\d+[A-Z]?)$")
_KOPREGEL = re.compile(r"^(?:–{5,}.*|.*STATUTE LAW OF THE BAHAMAS.*|.*\[CH\. ?\d+ – \d+|CH\. ?\d+ – \d+\].*)$")
_VERWIJZING = re.compile(r"^(?:\d+ of \d{4}.*|(?:Ch|S\.I|G\.N|E\.L\.A\.O)\. .*|\d+\.)$")
_EINDE = re.compile(r"^(?:(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH) )?SCHEDULES?\b")


def _id(wet_id: str) -> tuple[str, str]:
    m = re.fullmatch(r"([A-Z])-(\d{4}-\d{4})", wet_id)
    if not m:
        raise ValueError(f"ongeldig BS-id {wet_id!r} (verwacht bijv. S-1904-0037)")
    return m.group(1), m.group(2)


def _kaal(tekst: str) -> str:
    return "".join(tekst.split()).rstrip(".").lower()


def _inhoud(regels: list[str]) -> tuple[list[tuple[str, str]], set[str]]:
    """Secties (nummer, kop) en de tussenkopjes uit de inhoudsopgave."""
    secties: list[tuple[str, str]] = []
    kopjes: set[str] = set()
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
            kopjes.add(s)
    return [(n, k.rstrip(".")) for n, k in secties], kopjes


def _zonder_kantlijn(pagina: list[str], koppen: str) -> list[str]:
    """Bladzijde zonder lopende kopregels en zonder de kantlijnnoten die pypdf achteraan zet."""
    uit = [r for r in pagina if r.strip() and not _KOPREGEL.match(r.strip())]
    while uit:
        s = uit[-1].strip()
        if not (_VERWIJZING.match(s) or (len(s) < 40 and _kaal(s) in koppen)):
            break
        uit.pop()
    return uit


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    paginas = pdf_regels(data)
    alles = [r.strip() for p in paginas for r in p if r.strip() and not _KOPREGEL.match(r.strip())]
    begin = next((i for i, r in enumerate(alles) if r.startswith(("[Commencement", "[Assent"))), None)
    if begin is None:
        raise RuntimeError(f"Bahamaanse wet {wet_id}: begin van de wettekst niet gevonden")
    secties, kopjes = _inhoud(alles[:begin])
    if not secties:
        raise RuntimeError(f"Bahamaanse wet {wet_id}: geen inhoudsopgave gevonden")
    alle_koppen = {_kaal(k) for _, k in secties}
    koppen = "|".join(alle_koppen)
    regels = [r for p in paginas for r in _zonder_kantlijn(p, koppen)]
    regels = regels[next(i for i, r in enumerate(regels) if r.strip().startswith(("[Commencement", "[Assent"))) + 1:]
    jaren = [j for p in paginas for r in p for j in re.findall(r"(?:LRO \d+/|Original Service )(\d{4})", r)]

    artikelen: list[Artikel] = []
    pad: str | None = None
    huidig: dict | None = None
    volgende, i = 0, 0

    def sluit() -> None:
        nonlocal huidig
        if huidig:
            # Kantlijnnoten die midden op een bladzijde staan, worden een eigen alinea (kop of wetsverwijzing).
            alineas = huidig["regels"][:1] + [a for a in huidig["regels"][1:]
                                               if not (_VERWIJZING.match(a) or (_kaal(a) in alle_koppen and a.endswith(".")))]
            artikelen.append(Artikel(nummer=huidig["nr"], tekst="\n\n".join(alineas) or "(repealed)",
                                     opschrift=huidig["kop"], pad=huidig["pad"]))
        huidig = None

    while i < len(regels):
        s = regels[i].strip()
        i += 1
        if _PART.match(s):
            sluit()
            naam = []
            while i < len(regels) and regels[i].strip().isupper() and not _PART.match(regels[i].strip()):
                naam.append(regels[i].strip())
                i += 1
            pad = f"{s} — {' '.join(naam)}" if naam else s
            continue
        if m := _SECTIE.match(s):
            n = next((n for n in range(volgende, min(volgende + 4, len(secties))) if secties[n][0] == m.group(1)), None)
            if n is not None:
                sluit()
                huidig = {"nr": secties[n][0], "kop": secties[n][1], "regels": [m.group(2)], "pad": pad}
                volgende = n + 1
                continue
        if volgende == len(secties) and _EINDE.match(s):
            break
        if s in kopjes or huidig is None:
            continue
        vorige = huidig["regels"]
        if vorige[-1].endswith("-") and vorige[-1][-2:-1].isalpha() and s[0].islower():
            vorige[-1] = vorige[-1][:-1] + s
        elif s.startswith("(") or vorige[-1].endswith((".", ";", ":", "—", "–")):
            vorige.append(s)
        else:
            vorige[-1] += " " + s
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
        r = c.post(LIJST, data={"submit4": letter}, follow_redirects=True)
        r.raise_for_status()
        url = huidige_pdf(r.text, wet_id)
        time.sleep(3)
        d = c.get(url, follow_redirects=True)
        d.raise_for_status()
    return parse(d.content, wet_id, url, titel)
