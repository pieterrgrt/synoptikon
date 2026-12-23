"""AL: geconsolideerde wetten van de Fletorja Zyrtare (qbz.gov.al), het Albanese staatsblad (#272).

De JavaScript-app haalt alles zonder inloggen uit `https://qbz.gov.al/api/v1/`: `eli?path=/eli/ligj/…` geeft het
nummer van de akte, `acts/<nr>/versions` de geconsolideerde versies met `validFrom` en een Word- en pdf-bestand.
qbz.gov.al heeft geen robots.txt (het adres geeft de app zelf), gecontroleerd op 23-12-2026. Id = het ELI-pad zonder
`/eli/`. We nemen de jongste versie; het Word-bestand, of de pdf als dat nog het oude .doc-formaat is.

Opbouw: koppen (`PJESA`, `TITULLI`, `KREU`, `SEKSIONI`) met de ondertitel in kapitalen erna, dan `Neni 12` (of
`Neni 232/1`), soms met een opschrift op de regel erna, en de alinea's.
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date
from urllib.parse import quote
from xml.etree import ElementTree as ET

from . import Artikel, Geparseerd, pdftekst
from .http import client

BASIS = "https://qbz.gov.al"
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_ARTIKEL = re.compile(r"^Neni\s*([\dl]\d{0,3})((?:\s*/\s*\w{1,3})*)\s*(?:\*+)?$")
# Een kop in kapitalen zonder "KREU" ervoor: "FUSHA E ZBATIMIT TË KODIT".
_KAPITALEN = re.compile(r"^(?=(?:.*[A-ZÇË]){6})[^a-zçë0-9()]+$")
_KOP = re.compile(r"^(PJESA|TITULLI|KREU|SEKSIONI|NËNSEKSIONI)\b")
_RANG = {"PJESA": 0, "TITULLI": 1, "KREU": 2, "SEKSIONI": 3, "NËNSEKSIONI": 4}
# "A. Zotësia juridike": een tussenkopje in het Burgerlijk Wetboek, geen artikeltekst.
_TUSSENKOP = re.compile(r"^(?:[A-ZÇË]|[IVX]+)\.\s+[A-ZÇË][^.;:]{2,80}$")
# Alleen het Burgerlijk Wetboek zet het opschrift vóór "Neni"; in andere wetten is vette of gecentreerde tekst van alles.
_OPSCHRIFT_VOORAF = {"ligj/1994/07/29/7850"}
# Na het slotartikel: ondertekening, afkondiging en (bij de Grondwet) de bijlage, die we niet meenemen.
_EINDE = re.compile(r"^(?:KRYETARI\b|Shpallur me dekret|Miratuar (?:me referendum|nga Kuvendi|me ligjin nr\. 8417)|ANEKS\b)")


def _alinea_tekst(p: ET.Element) -> str:
    return " ".join("".join((e.text or "") if e.tag == _W + "t" else " " if e.tag in (_W + "tab", _W + "br") else ""
                            for e in p.iter()).split())


def _is_opschrift(p: ET.Element) -> bool:
    """Gecentreerd en helemaal vet of in kapitaalopmaak: zo zet het Burgerlijk Wetboek het opschrift vóór "Neni"."""
    uitlijning = p.find(f"{_W}pPr/{_W}jc")
    if uitlijning is None or uitlijning.get(_W + "val") != "center":
        return False
    runs = [r for r in p.iter(_W + "r") if any((t.text or "").strip() for t in r.iter(_W + "t"))]
    def aan(r: ET.Element, naam: str) -> bool:
        el = r.find(f"{_W}rPr/{_W}{naam}")
        return el is not None and el.get(_W + "val") not in ("0", "false")

    return bool(runs) and all(aan(r, "b") or aan(r, "caps") for r in runs)


def _docx_regels(data: bytes) -> list[tuple[str, bool]]:
    wortel = ET.fromstring(zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml"))
    return [(_alinea_tekst(p), _is_opschrift(p)) for p in wortel.iter(_W + "p")]


def _pdf_regels(data: bytes) -> list[str]:
    return [" ".join(r.split()) for pagina in pdftekst.regels(data) for r in pagina if not r.strip().isdigit()]


def _neni_volgt(alle: list[tuple[str, bool]], i: int) -> bool:
    for regel, vet_midden in alle[i + 1:]:
        if regel and not vet_midden:
            return bool(_ARTIKEL.match(regel))
        if _ARTIKEL.match(regel):
            return True
    return False


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    pdf = data.startswith(b"%PDF")
    artikelen: list[Artikel] = []
    koppen: dict[int, str] = {}
    nummer: str | None = None
    opschrift: str | None = None
    pad: str | None = None
    regels: list[str] = []
    open_kop: int | None = None
    scheiding = " · "
    volgend: str | None = None  # opschrift dat vóór het volgende "Neni" staat

    def sluit() -> None:
        nonlocal nummer, opschrift, regels
        if nummer is not None and (regels or opschrift):
            # Een pdf breekt regels midden in een zin; Word geeft alinea's.
            tekst = re.sub(r"\s+", " ", " ".join(regels)) if pdf else "\n\n".join(regels)
            artikelen.append(Artikel(nummer=nummer, opschrift=opschrift if tekst else None,
                                     tekst=tekst or opschrift, pad=pad))
        nummer, opschrift, regels = None, None, []

    alle = [(r, False) for r in _pdf_regels(data)] if pdf else _docx_regels(data)
    for i, (regel, vet_midden) in enumerate(alle):
        vet_midden = vet_midden and wet_id in _OPSCHRIFT_VOORAF
        if not regel:
            continue
        if artikelen and _EINDE.match(regel):
            break
        if m := _ARTIKEL.match(regel):
            sluit()
            # "Neni l006" is een tikfout in het Burgerlijk Wetboek.
            nummer = m[1].replace("l", "1") + re.sub(r"\s", "", m[2])
            pad = " › ".join(koppen[k] for k in sorted(koppen)) or None
            open_kop = None
            opschrift, volgend = volgend, None
        elif (m := _KOP.match(regel)) and len(regel) < 100:
            sluit()
            volgend = None
            open_kop, scheiding = _RANG[m[1]], " · "
            koppen = {k: v for k, v in koppen.items() if k < open_kop}
            koppen[open_kop] = regel
        elif open_kop is not None and nummer is None and regel.isupper():
            koppen[open_kop] += f"{scheiding}{regel}"
            scheiding = " "
        elif _TUSSENKOP.match(regel):
            sluit()
            open_kop = None
        # Alleen als er echt een "Neni" volgt: "Dispozitë kalimtare" na het laatste artikel is tekst, geen opschrift.
        elif vet_midden and _neni_volgt(alle, i) and not regel.isupper() and len(regel) < 110 and regel[-1] not in ".;:," and (
                nummer is not None and regels or nummer is None and (open_kop is None or " · " in koppen[open_kop])):
            sluit()
            open_kop, volgend = None, f"{volgend} {regel}" if volgend else regel
        elif nummer is not None and regels and _KAPITALEN.match(regel):
            sluit()
        elif nummer is not None:
            # Een pdf (de Grondwet) heeft geen opschriften: daar is de eerste regel het begin van de zin.
            if pdf or regels:
                regels.append(regel)
            elif opschrift is None and len(regel) < 110 and regel[0].isupper() and regel[-1] not in ".;:,":
                opschrift = regel
            elif opschrift and regel[0].islower() and not re.match(r"^[a-zçë]{1,2}\)", regel) and regel[-1] not in ".;:,":
                opschrift += f" {regel}"  # opschrift over twee alinea's
            else:
                regels.append(regel)
    sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie or date.today().isoformat(),
                      bron_url=bron_url or f"{BASIS}/eli/{wet_id}", artikelen=artikelen, ruw=data,
                      ruw_extensie="pdf" if pdf else "docx")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        def haal(pad: str):
            r = c.get(BASIS + pad)
            r.raise_for_status()
            return r

        akte = haal(f"/api/v1/eli?path={quote('/eli/' + wet_id)}").json()["actId"]
        versie = max(haal(f"/api/v1/acts/{akte}/versions").json(), key=lambda v: (v["validFrom"], v["versionNo"]))
        data = haal(versie["word"]["url"]).content
        if not data.startswith(b"PK"):
            data = haal(versie["pdf"]["url"]).content
    return parse(data, wet_id, f"{BASIS}/eli/{wet_id}", titel, versie["validFrom"])
