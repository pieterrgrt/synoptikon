"""AU: Federal Register of Legislation (legislation.gov.au), laatste compilation als Word.

De open OData-API `https://api.prod.legislation.gov.au/v1/` geeft de metadata van de laatste compilation
(`versions/Find`) en de tekst als docx (`documents/find`, `format='Word'`), per volume. Grote Acts bestaan uit
meer volumes; we vragen volume 1, 2, … tot 404. robots.txt van www.legislation.gov.au vraagt `Crawl-delay: 10`,
dus tussen twee downloads binnen één `haal_op` wachten we 10 seconden.

De docx lezen we zonder extra afhankelijkheid: `zipfile` plus `xml.etree.ElementTree` op `word/document.xml`.
Elke `<w:p>` heeft een stijl (`w:pStyle/@w:val`): de tekst is de samengevoegde `w:t` van de alinea, `w:tab` wordt
een spatie.

* `ActHead5`: begin van een section ("18  Misleading or deceptive conduct"); het eerste token is het nummer, de rest
  het opschrift;
* `ActHead1`–`ActHead4`: Chapter/Part/Division/Subdivision, samen het pad; een kop op niveau n wist de koppen
  eronder;
* alle overige stijlen (behalve `TOC*`, `Header*`, `Footer*` en `ENotes*`) vormen de tekst van de lopende section,
  één regel per alinea;
* alles vóór de eerste `ActHead5` en alle `TOC*`-alinea's vallen weg.

Bij een `ActHead1` die met `Schedule` begint, of bij het begin van de Endnotes (`ENotes*` of een kop `Endnotes`),
houden we op: schedules (zoals de Australian Consumer Law in schedule 2 van de CCA) zijn een latere opdracht.
Een herhaald nummer valt weg (de eerste telt); een section zonder tekst wordt "(repealed)" als de kop `Repealed`
bevat, anders overgeslagen.
"""
from __future__ import annotations

import io
import re
import time
import xml.etree.ElementTree as ET
import zipfile

from . import Artikel, Geparseerd
from .http import client

API = "https://api.prod.legislation.gov.au/v1/"
WEB = "https://www.legislation.gov.au/{id}/latest/text"
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _stijl(alinea: ET.Element) -> str:
    ppr = alinea.find(_W + "pPr")
    if ppr is None:
        return ""
    ps = ppr.find(_W + "pStyle")
    return (ps.get(_W + "val") if ps is not None else "") or ""


def _alinea_tekst(alinea: ET.Element) -> str:
    delen: list[str] = []
    for el in alinea.iter():
        if el.tag == _W + "t":
            delen.append(el.text or "")
        elif el.tag == _W + "tab":
            delen.append(" ")
    return re.sub(r"\s+", " ", "".join(delen)).strip()


def _document(data: bytes) -> ET.Element:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return ET.fromstring(z.read("word/document.xml"))


def parse(data: list[bytes] | bytes, id: str, meta: dict | None = None, titel: str | None = None) -> Geparseerd:
    volumes = [data] if isinstance(data, (bytes, bytearray)) else list(data)
    gezien: set[str] = set()
    artikelen: list[Artikel] = []
    pad: list[tuple[int, str]] = []
    # (nummer, opschrift, kop, pad, regels) van de lopende section
    huidig: tuple[str, str | None, str, list[str], list[str]] | None = None
    gestart = False
    gestopt = False

    def sluit() -> None:
        nonlocal huidig
        if huidig is None:
            return
        nr, opschrift, kop, p, regels = huidig
        tekst = "\n".join(regels)
        if tekst:
            artikelen.append(Artikel(nummer=nr, tekst=tekst, opschrift=opschrift, pad=" › ".join(p) or None))
        elif "repealed" in kop.casefold():
            artikelen.append(Artikel(nummer=nr, tekst="(repealed)", opschrift=opschrift, pad=" › ".join(p) or None))
        huidig = None

    for inhoud in volumes:
        if gestopt:
            break
        root = _document(inhoud)
        for p in root.iter(_W + "p"):
            stijl = _stijl(p)
            tekst = _alinea_tekst(p)
            if stijl.startswith("TOC"):
                continue
            if stijl.startswith("ENotes"):
                gestopt = True
                break
            if stijl in ("ActHead1", "ActHead2") and tekst.casefold() == "endnotes":
                gestopt = True
                break
            if stijl == "ActHead1" and tekst.startswith("Schedule"):
                gestopt = True
                break
            if stijl in ("ActHead1", "ActHead2", "ActHead3", "ActHead4"):
                if not tekst:
                    continue
                niveau = int(stijl[-1])
                pad = [k for k in pad if k[0] < niveau]
                pad.append((niveau, tekst))
                continue
            if stijl == "ActHead5":
                sluit()
                gestart = True
                delen = tekst.split(None, 1)
                if not delen:
                    continue
                nr = delen[0]
                if nr in gezien:
                    continue
                gezien.add(nr)
                opschrift = delen[1].strip() if len(delen) > 1 else None
                huidig = (nr, opschrift, tekst, [t for _, t in pad], [])
                continue
            if not gestart or huidig is None:
                continue
            if stijl.startswith("Header") or stijl.startswith("Footer"):
                continue
            if tekst:
                huidig[4].append(tekst)
    sluit()

    meta = meta or {}
    comp, reg = meta.get("compilationNumber"), meta.get("registerId")
    versie = f"Compilation No. {comp} ({reg})" if comp not in (None, "") and reg else id
    if titel is None:
        titel = meta.get("name") or id
    return Geparseerd(wet_id=id, titel=titel, versie=versie, bron_url=WEB.format(id=id), artikelen=artikelen,
                      ruw=bytes(volumes[0]) if volumes else b"", ruw_extensie="docx")


def haal_op(id: str, titel: str | None = None) -> Geparseerd:
    """`id`: Federal Register-id (bijv. 'C2004A02944' voor de Insurance Contracts Act 1984)."""
    with client(timeout=180.0) as c:
        r = c.get(API + f"versions/Find(titleId='{id}',asAtSpecification='Latest')")
        r.raise_for_status()
        meta = r.json()
        volumes: list[bytes] = []
        nr = 1
        while True:
            if nr > 1:
                time.sleep(10)
            r = c.get(API + f"documents/find(titleid='{id}',asatspecification='Latest',type='Primary',format='Word',"
                            f"uniqueTypeNumber=0,volumeNumber={nr},rectificationVersionNumber=0)")
            if r.status_code == 404:
                # Losse (één-volume)wetten staan in de API op volumeNumber 0; meer volumige wetten op 1..n.
                if not volumes and nr == 1:
                    nr = 0
                    continue
                break
            r.raise_for_status()
            volumes.append(r.content)
            if nr == 0:
                break
            nr += 1
    return parse(volumes, id, meta, titel)
