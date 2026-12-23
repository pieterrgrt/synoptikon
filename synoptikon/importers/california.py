"""US-CA: Californische codes uit de publieke PUBINFO-bulkdownload.

`downloads.leginfo.legislature.ca.gov` heeft geen robots.txt (21-12-2026). Het
gewone `leginfo.legislature.ca.gov` sluit juist alle geautomatiseerde toegang
uit en wordt daarom niet gebruikt. De publieke readme documenteert de data,
maar geen afzonderlijke hergebruiklicentie.

De nieuwste sessie-zip staat in de index als `pubinfo_<jaar>.zip`. Die bevat
backtick-gescheiden tabellen en per sectie een CAML-XML-bestand:

* `CODES_TBL.dat`: code en naam van alle geldende codes;
* `LAW_SECTION_TBL.dat`: sectienummer, versie-id, historie en lob-bestand;
* `LAW_TOC_SECTIONS_TBL.dat`: volgorde en boompad van elke sectie;
* `LAW_TOC_TBL.dat`: de koppen bij de voorouders van dat boompad.

De download gaat streamend naar een tijdelijk bestand, niet in het geheugen.
Alleen de gevraagde code komt in een compacte bron-zip en wordt geparseerd.
"""
from __future__ import annotations

import csv
import io
import re
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile
from datetime import date
from urllib.parse import urljoin

from . import Artikel, Geparseerd
from .http import client

INDEX = "https://downloads.leginfo.legislature.ca.gov/"
TITELS = {
    "CIV": "California Civil Code",
    "COM": "California Commercial Code",
    "CCP": "California Code of Civil Procedure",
}
TABELLEN = ("CODES_TBL.dat", "LAW_SECTION_TBL.dat", "LAW_TOC_SECTIONS_TBL.dat", "LAW_TOC_TBL.dat")
_PUBINFO = re.compile(r'href="pubinfo_(20\d{2})\.zip"', re.I)
# "Operative January 1, 2031" in de historie: die versie geldt nog niet. `\b` slaat "Inoperative" over.
_LATER = re.compile(r"\b(Conditionally operative|(?:Operative|operative) (?:on )?([A-Z][a-z]+ \d{1,2}, \d{4}))")
_MAANDEN = ("January February March April May June July August September October November December").split()
_BEREIK = re.compile(r"\s*\[[^\][]*\]\s*$")


def _code(wet_id: str) -> str:
    code = wet_id.upper()
    if code not in TITELS:
        raise ValueError(f"Onbekende Californische code {wet_id!r}; verwacht CIV, COM of CCP")
    return code


def _rijen(z: zipfile.ZipFile, naam: str):
    """Lees een PUBINFO-tabel als stream van rijen (MySQL-export met backticks)."""
    with z.open(naam) as ruw:
        with io.TextIOWrapper(ruw, encoding="utf-8-sig", newline="") as tekst:
            yield from csv.reader(tekst, delimiter="\t", quotechar="`")


def _csv(rijen) -> bytes:
    uit = io.StringIO(newline="")
    schrijver = csv.writer(uit, delimiter="\t", quotechar="`", quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    schrijver.writerows(rijen)
    return uit.getvalue().encode("utf-8")


def _paden(treepath: str) -> list[str]:
    delen = treepath.split(".")
    return [".".join(delen[:i]) for i in range(1, len(delen) + 1)]


def _selectie(z: zipfile.ZipFile, wet_id: str) -> dict[str, list[list[str]]]:
    """De vier tabellen beperken tot één code, in de volgorde van de echte inhoudsopgave."""
    secties = [r for r in _rijen(z, "LAW_SECTION_TBL.dat") if len(r) > 17 and r[1] == wet_id and r[15] == "Y"]
    per_versie = {r[7]: r for r in secties}
    toc = [r for r in _rijen(z, "LAW_TOC_SECTIONS_TBL.dat") if len(r) > 12 and r[1] == wet_id and r[11] in per_versie]
    toc.sort(key=lambda r: int(r[12]))
    if not toc or len(toc) != len(secties):
        raise ValueError(f"Californië {wet_id}: {len(toc)} van {len(secties)} secties in de inhoudsopgave")
    paden = {p for r in toc for p in _paden(r[2])}
    koppen = [r for r in _rijen(z, "LAW_TOC_TBL.dat")
              if len(r) > 14 and r[0] == wet_id and r[7] == "Y" and r[13] in paden]
    codes = [r for r in _rijen(z, "CODES_TBL.dat") if len(r) > 1 and r[0] == wet_id]
    return {"CODES_TBL.dat": codes, "LAW_SECTION_TBL.dat": secties,
            "LAW_TOC_SECTIONS_TBL.dat": toc, "LAW_TOC_TBL.dat": koppen}


def _filter(z: zipfile.ZipFile, wet_id: str) -> bytes:
    """Maak een compacte bewijs-zip met uitsluitend de tabellen en lob's van deze code."""
    tabellen = _selectie(z, wet_id)
    uit = io.BytesIO()
    with zipfile.ZipFile(uit, "w", zipfile.ZIP_DEFLATED) as gefilterd:
        for naam in TABELLEN:
            gefilterd.writestr(naam, _csv(tabellen[naam]))
        for rij in tabellen["LAW_SECTION_TBL.dat"]:
            gefilterd.writestr(rij[14], z.read(rij[14]))
    return uit.getvalue()


def _lokaal(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _xml_tekst(el: ET.Element) -> str:
    """Tekst zonder opmaak; kleinkapitaal blijft aan elkaar, regels en celgrenzen krijgen witruimte."""
    delen: list[str] = []

    def loop(e: ET.Element) -> None:
        tag = _lokaal(e.tag)
        if tag in {"br", "td", "tr"}:
            delen.append(" ")
        if e.text:
            delen.append(e.text)
        for kind in e:
            loop(kind)
            if kind.tail:
                delen.append(kind.tail)
        if tag in {"br", "td", "tr"}:
            delen.append(" ")

    loop(el)
    return re.sub(r"\s+", " ", "".join(delen)).strip()


def _artikeltekst(data: bytes) -> str:
    root = ET.fromstring(data)
    return "\n\n".join(t for el in root if (t := _xml_tekst(el)))


def _kop(tekst: str) -> str:
    return _BEREIK.sub("", tekst).strip()


def _geldt_vanaf(historie: str) -> date:
    """Vanaf wanneer deze versie geldt: `date.min` als de historie geen latere werking noemt."""
    vanaf = date.min
    for m in _LATER.finditer(historie):
        if m.group(2) is None:  # voorwaardelijk: geldt misschien nooit
            return date.max
        maand, dag, jaar = m.group(2).replace(",", "").split()
        if maand in _MAANDEN:
            vanaf = max(vanaf, date(int(jaar), _MAANDEN.index(maand) + 1, int(dag)))
    return vanaf


def _geldende_versies(secties: list[list[str]], vandaag: date) -> set[str]:
    """Per sectienummer één versie-id. De tabel houdt een geldende en een latere versie allebei op actief."""
    per_nummer: dict[str, list[list[str]]] = {}
    for r in secties:
        per_nummer.setdefault(r[2], []).append(r)
    uit = set()
    for versies in per_nummer.values():
        datums = [(_geldt_vanaf(r[13]), r) for r in versies]
        geldend = [(d, r) for d, r in datums if d <= vandaag]
        # De laatst ingegane versie; gelden ze allemaal pas later, dan de eerstkomende.
        keuze = max(geldend, key=lambda x: x[0]) if geldend else min(datums, key=lambda x: x[0])
        uit.add(keuze[1][7])
    return uit


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    """Parse een door `_filter` gemaakte bron-zip; de tests gebruiken zo'n zip zonder netwerk."""
    wet_id = _code(wet_id)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        tabellen = _selectie(z, wet_id)
        secties = {r[7]: r for r in tabellen["LAW_SECTION_TBL.dat"]}
        koppen = {r[13]: _kop(r[6]) for r in tabellen["LAW_TOC_TBL.dat"]}
        artikelen: list[Artikel] = []
        geldend = _geldende_versies(tabellen["LAW_SECTION_TBL.dat"], date.today())
        for toc in tabellen["LAW_TOC_SECTIONS_TBL.dat"]:
            if toc[11] not in geldend:
                continue
            sectie = secties[toc[11]]
            tekst = _artikeltekst(z.read(sectie[14]))
            if not tekst:
                continue
            pad = " › ".join(koppen[p] for p in _paden(toc[2]) if koppen.get(p)) or None
            artikelen.append(Artikel(nummer=toc[3].rstrip("."), tekst=tekst, pad=pad))
        datums = [r[17][:10] for r in tabellen["LAW_SECTION_TBL.dat"] if len(r[17]) >= 10]
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or TITELS[wet_id],
        versie=versie or max(datums, default=date.today().isoformat()),
        bron_url=bron_url or INDEX,
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="zip",
    )


def nieuwste_zip(index_html: str) -> str:
    """De hoogste sessie uit de officiële directory-index (niet een dagelijkse wijzigingszip)."""
    jaren = [int(j) for j in _PUBINFO.findall(index_html)]
    if not jaren:
        raise ValueError("Geen volledige PUBINFO-sessie-zip in de Californische downloadindex")
    return urljoin(INDEX, f"pubinfo_{max(jaren)}.zip")


# De zip is tot ruim 1 GB en bevat alle codes: per ronde één keer ophalen, de drie gefilterde codes even bewaren.
_BEWAARD: dict[str, tuple[float, dict[str, bytes]]] = {}
_HOUDBAAR = 6 * 3600


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    wet_id = _code(wet_id)
    with client(timeout=300.0) as c:
        r = c.get(INDEX)
        r.raise_for_status()
        url = nieuwste_zip(r.text)
        tijd, codes = _BEWAARD.get(url, (0.0, {}))
        if wet_id in codes and time.monotonic() - tijd < _HOUDBAAR:
            return parse(codes[wet_id], wet_id, bron_url=url, titel=titel)
        # Een TemporaryFile staat buiten het geheugen en wordt door het OS na het sluiten verwijderd.
        with tempfile.TemporaryFile(prefix="synoptikon-ca-") as tijdelijk:
            with c.stream("GET", url) as antwoord:
                antwoord.raise_for_status()
                for blok in antwoord.iter_bytes(1 << 20):
                    tijdelijk.write(blok)
            tijdelijk.seek(0)
            with zipfile.ZipFile(tijdelijk) as z:
                data = _filter(z, wet_id)
                codes = {wet_id: data}
                for andere in TITELS.keys() - codes.keys():
                    try:
                        codes[andere] = _filter(z, andere)
                    except (ValueError, KeyError):
                        pass  # die wet meldt zijn eigen fout als erom gevraagd wordt
        _BEWAARD[url] = (time.monotonic(), codes)
    return parse(data, wet_id, bron_url=url, titel=titel)
