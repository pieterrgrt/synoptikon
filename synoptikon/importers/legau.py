"""AU: Federal Register of Legislation (legislation.gov.au), laatste compilation als Word.

De open OData-API `https://api.prod.legislation.gov.au/v1/` geeft de metadata van de laatste compilation
(`versions/Find`) en de tekst als docx (`documents/find`, `format='Word'`), per volume. Grote Acts bestaan uit
meer volumes; we vragen volume 1, 2, … tot 404. robots.txt van www.legislation.gov.au vraagt `Crawl-delay: 10`,
dus tussen twee downloads binnen één `haal_op` wachten we 10 seconden.

Voor oudere compilaties geeft de API bij `format='Word'` een binair .doc (begint met `d0cf11e0`). Het bestandstype
herkennen we aan de inhoud; bij een .doc halen we dezelfde volumes als `format='Epub'` op (#416). In de epub is de
klasse van elke `<p>` de Word-stijl (`ActHead5`, ...), dus de verdere verwerking is gelijk.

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
from html.parser import HTMLParser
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


OLE_KOP = bytes.fromhex("d0cf11e0a1b11ae1")


class OnleesbaarFormaat(ValueError):
    """Het bestand van de API is geen docx of epub (bijv. een binair Word-bestand, .doc)."""


class _EpubAlineas(HTMLParser):
    """Haalt uit een epub-html de alinea's als (stijl, tekst); de klasse van <p> is de Word-stijl (ActHead5, ...)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.alineas: list[tuple[str, str]] = []
        self._stijl: str | None = None
        self._delen: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.sluit()
            self._stijl = dict(attrs).get("class") or ""
            self._delen = []
        elif tag == "br" and self._stijl is not None:
            self._delen.append(" ")

    def handle_endtag(self, tag):
        if tag == "p":
            self.sluit()

    def handle_data(self, data):
        if self._stijl is not None:
            self._delen.append(data)

    def sluit(self) -> None:
        if self._stijl is not None:
            self.alineas.append((self._stijl, re.sub(r"\s+", " ", "".join(self._delen)).strip()))
        self._stijl = None


def controleer_formaat(data: bytes) -> None:
    """Herkent het bestandstype aan de inhoud; een .doc (OLE) of ander niet-zip-bestand geeft OnleesbaarFormaat."""
    if data[:8] == OLE_KOP:
        raise OnleesbaarFormaat("binair Word-bestand (.doc); docx en epub worden gelezen")
    if data[:2] != b"PK":
        raise OnleesbaarFormaat(f"geen docx of epub (begint met {data[:4].hex() or 'niets'})")


def _is_docx(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return "word/document.xml" in z.namelist()
    except zipfile.BadZipFile:
        return False


def _alineas(data: bytes) -> list[tuple[str, str]]:
    """(stijl, tekst) per alinea, uit docx of epub (herkend aan de inhoud, niet aan de aanduiding van de API)."""
    controleer_formaat(data)
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise OnleesbaarFormaat("beschadigde zip") from e
    with z:
        namen = z.namelist()
        if "word/document.xml" in namen:
            root = ET.fromstring(z.read("word/document.xml"))
            return [(_stijl(p), _alinea_tekst(p)) for p in root.iter(_W + "p")]
        paginas = sorted(n for n in namen if n.lower().endswith((".html", ".xhtml")))
        if not paginas:
            raise OnleesbaarFormaat("zip zonder word/document.xml of html-pagina's")
        ontleder = _EpubAlineas()
        for n in paginas:
            ontleder.feed(z.read(n).decode("utf-8", "replace"))
        ontleder.close()
        ontleder.sluit()
        return ontleder.alineas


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
        for stijl, tekst in _alineas(inhoud):
            if stijl.startswith("TOC"):
                continue
            if stijl.startswith(("ENote", "EndNote", "NotesSection")):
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
                      ruw=bytes(volumes[0]) if volumes else b"",
                      ruw_extensie="docx" if volumes and _is_docx(bytes(volumes[0])) else "epub")


def haal_op(id: str, titel: str | None = None) -> Geparseerd:
    """`id`: Federal Register-id (bijv. 'C2004A02944' voor de Insurance Contracts Act 1984).

    Oudere compilaties geeft de API als binair Word-bestand (.doc); dan halen we dezelfde volumes als epub op (#416).
    """
    try:
        return _haal_op(id, titel, "Word")
    except OnleesbaarFormaat:
        return _haal_op(id, titel, "Epub")


def _haal_op(id: str, titel: str | None, formaat: str) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(API + f"versions/Find(titleId='{id}',asAtSpecification='Latest')")
        r.raise_for_status()
        meta = r.json()
        volumes: list[bytes] = []
        nr = 1
        while True:
            if nr > 1:
                time.sleep(10)
            r = c.get(API + f"documents/find(titleid='{id}',asatspecification='Latest',type='Primary',format='{formaat}',"
                            f"uniqueTypeNumber=0,volumeNumber={nr},rectificationVersionNumber=0)")
            if r.status_code == 404:
                # Losse (één-volume)wetten staan in de API op volumeNumber 0; meer volumige wetten op 1..n.
                if not volumes and nr == 1:
                    nr = 0
                    continue
                break
            r.raise_for_status()
            controleer_formaat(r.content)
            volumes.append(r.content)
            if nr == 0:
                break
            nr += 1
    return parse(volumes, id, meta, titel)
