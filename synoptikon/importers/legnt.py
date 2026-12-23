"""AU-NT: Northern Territory Legislation (legislation.nt.gov.au, Office of the Parliamentary Counsel), geldende tekst als pdf.

Id = slug van de wetpagina (`sale-of-goods-act-1972` → `/en/Legislation/SALE-OF-GOODS-ACT-1972`). Die pagina noemt
`/api/sitecore/Act/PDF?id=<n>`; de pdf levert de tekst via `pdftekst`. De inhoudsopgave (`Table of provisions`) geeft per
section het nummer en de volledige kop: daaraan worden de koppen in de wettekst herkend, ook als ze over twee regels
lopen. Parts, Divisions en Subdivisions vormen het pad. Lopende kopregels, bijlagen en eindnoten vallen weg.

robots.txt sluit alleen twee controlebots van Siteimprove uit. Het auteursrechtbeleid op /en/Footer/Terms-of-Use geeft
iedereen toestemming om wetgeving te publiceren, mits ze niet als officiële versie wordt voorgesteld, het wapen niet
wordt gebruikt en de tekst juist en niet misleidend wordt weergegeven (nagelezen 23-12-2026).
"""
from __future__ import annotations

import re
import time
from datetime import datetime

from . import Artikel, Geparseerd
from .http import client
from .pdftekst import regels as pdf_regels

PAGINA = "https://legislation.nt.gov.au/en/Legislation/{naam}"
PDF = "https://legislation.nt.gov.au/api/sitecore/Act/PDF?id={nr}"
_SECTIE = re.compile(r"^(\d+[A-Z]*) +(\S.*)$")
_KOP = re.compile(r"^(Part|Division|Subdivision) ([0-9A-Z]+) +([A-Z].*)$")
_PUNTJES = re.compile(r" ?\.{2,} *\d+$")
_LOPEND = re.compile(r"^.+ \d{4} (?:\d+|[ivxl]+)$")  # lopende kopregel: `Sale of Goods Act 1972 3`
_EINDE = re.compile(r"^(?:ENDNOTES|Schedule(?: \d+[A-Z]?)?(?: [A-Z].*)?)$")
_NIVEAU = {"Part": 0, "Division": 1, "Subdivision": 2}


def _id(wet_id: str) -> str:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", wet_id):
        raise ValueError(f"ongeldig NT-id {wet_id!r} (verwacht bijv. sale-of-goods-act-1972)")
    return wet_id


def _kaal(tekst: str) -> str:
    return "".join(tekst.split())


def _zonder_kop(pagina: list[str]) -> list[str]:
    for i, regel in enumerate(pagina[:10]):
        if _LOPEND.match(regel.strip()):
            return pagina[i + 1:]
    return pagina


def _inhoud(regels: list[str]) -> tuple[list[tuple[str, str]], dict[str, str]]:
    """Secties (nummer, kop) in volgorde en de tussenkoppen (kale tekst → volledige kop) uit de inhoudsopgave."""
    secties: list[tuple[str, str]] = []
    koppen: list[str] = []
    open_sectie: str | None = None
    open_kop = False
    for regel in regels:
        s = regel.strip()
        if s == "ENDNOTES" or s.startswith("Schedule"):
            open_kop = False
        elif open_sectie is not None:
            open_sectie += " " + s
        elif _SECTIE.match(s):
            open_sectie, open_kop = s, False
        elif _KOP.match(s):
            koppen.append(s)
            open_kop = True
        elif open_kop and s:
            koppen[-1] += " " + s
        if open_sectie is not None and _PUNTJES.search(open_sectie):
            m = _SECTIE.match(_PUNTJES.sub("", open_sectie))
            secties.append((m.group(1), " ".join(m.group(2).split())))
            open_sectie = None
    return secties, {_kaal(k): " ".join(k.split()) for k in koppen}


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    paginas = pdf_regels(data)
    begin = next((i for i, p in enumerate(paginas)
                  if any(r.startswith("As in force at") for r in p[:14]) and any(r.startswith("An Act") for r in p[:20])), None)
    if begin is None:
        raise RuntimeError(f"Northern Territory {wet_id}: begin van de wettekst niet gevonden")
    secties, koppen = _inhoud([r for p in paginas[:begin] for r in _zonder_kop(p)])
    voorpagina = [r.strip() for r in paginas[0]]
    datum = next((r.removeprefix("As in force at ") for r in voorpagina if r.startswith("As in force at ")), None)
    if datum is None or not secties:
        raise RuntimeError(f"Northern Territory {wet_id}: geen datum of inhoudsopgave gevonden")
    versie = datetime.strptime(datum, "%d %B %Y").date().isoformat()

    regels = [r for p in paginas[begin:] for r in _zonder_kop(p)]
    artikelen: list[Artikel] = []
    pad: list[str | None] = [None, None, None]
    huidig: dict | None = None
    volgende, i = 0, 0

    def sluit() -> None:
        nonlocal huidig
        if huidig:
            artikelen.append(Artikel(nummer=huidig["nr"], tekst="\n\n".join(huidig["regels"]) or "(repealed)",
                                     opschrift=huidig["kop"], pad=huidig["pad"]))
        huidig = None

    def kop_op(i: int, eerste: str, verwacht: list[str]) -> tuple[str, int] | None:
        """De kop uit `verwacht` (kale tekst) die op regel i begint, eventueel over meer regels."""
        stuk, j = _kaal(eerste), i
        while stuk not in verwacht and any(v.startswith(stuk) for v in verwacht) and j + 1 < len(regels):
            j += 1
            stuk += _kaal(regels[j])
        return (stuk, j + 1) if stuk in verwacht else None

    while i < len(regels):
        r = regels[i].rstrip()
        s = r.strip()
        if not s:
            i += 1
            continue
        if _KOP.match(r) and (k := kop_op(i, r, list(koppen))):
            sluit()
            niveau = _NIVEAU[r.split()[0]]
            pad[niveau:] = [koppen[k[0]]] + [None] * (2 - niveau)
            i = k[1]
            continue
        # De volgende sections in de volgorde van de inhoudsopgave; een paar mogen in de tekst ontbreken.
        if m := _SECTIE.match(r):
            gevonden = None
            for n in range(volgende, min(volgende + 4, len(secties))):
                if secties[n][0] == m.group(1) and (k := kop_op(i, m.group(2), [_kaal(secties[n][1])])):
                    gevonden = (n, k[1])
                    break
            if gevonden:
                sluit()
                n, i = gevonden
                huidig = {"nr": secties[n][0], "kop": secties[n][1], "regels": [], "pad": " › ".join(x for x in pad if x) or None}
                volgende = n + 1
                continue
        if volgende == len(secties) and _EINDE.match(r):
            break
        if huidig:
            vorige = huidig["regels"]
            if r.startswith((" ", "(")) or not vorige or vorige[-1].endswith((".", ";", ":", "–", "—")):
                vorige.append(s)
            else:
                vorige[-1] += " " + s
        i += 1
    sluit()
    if len(artikelen) < 0.9 * len(secties):
        raise RuntimeError(f"Northern Territory {wet_id}: {len(artikelen)} van {len(secties)} sections uit de inhoudsopgave gevonden")
    naam = next((r for r in voorpagina if re.search(r"\b(?:ACT|CODE)\b.*\d{4}$", r)), "")
    return Geparseerd(wet_id=wet_id, titel=titel or naam.title() or f"Northern Territory {wet_id}", versie=versie,
                      bron_url=bron_url or PAGINA.format(naam=wet_id.upper()), artikelen=artikelen,
                      ruw=data, ruw_extensie="pdf")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    wet_id = _id(wet_id)
    pagina = PAGINA.format(naam=wet_id.upper())
    with client(timeout=180.0) as c:
        r = c.get(pagina, follow_redirects=True)
        r.raise_for_status()
        m = re.search(r"api/sitecore/Act/PDF\?id=(\d+)", r.text)
        if not m:
            raise RuntimeError(f"Northern Territory {wet_id}: geen pdf op de wetpagina")
        time.sleep(2)
        d = c.get(PDF.format(nr=m.group(1)), follow_redirects=True)
        d.raise_for_status()
    return parse(d.content, wet_id, pagina, titel)
