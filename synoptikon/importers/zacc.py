"""Constitutional Court of South Africa, uit het archief van het hof (collections.concourt.org.za, DSpace; #327).

De lijst komt uit OAI-PMH (`/server/oai/request`), de dienst van het archief om te oogsten; de zoek- en
bladerpagina's (`/*/discover`, `/browse`) sluit robots.txt uit en die gebruiken we niet (23-12-2026). Per jaar een set
met de zaken; van elke zaak de bestanden, waaruit we alleen de uitspraak zelf nemen.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from datetime import date
from urllib.parse import unquote

from sqlalchemy.orm import Session

from . import uitspraak_opslag as opslag

OAI = "https://collections.concourt.org.za/server/oai/request"
_O = "{http://www.openarchives.org/OAI/2.0/}"
_X = "{http://www.lyncode.com/xoai}"
_ZACC = re.compile(r"\[\d{4}\]\s+ZACC\s+\d+")
_BEGIN = re.compile(r"^(?:\[\d{1,3}\]\s*\S|ORDER\b|JUDGMENT\b)")
_NIET = re.compile(r"summary|earlier|word format|media|heads of|application|affidavit", re.I)


def _elementen(el, *pad: str) -> list:
    laag = [el]
    for naam in pad:
        laag = [k for e in laag for k in e if k.get("name") == naam]
    return laag


def _waarden(md, *pad: str) -> list[str]:
    return [" ".join(html.unescape(f.text).split()) for e in _elementen(md, *pad)
            for f in e.iter(f"{_X}field") if f.get("name") == "value" and f.text]


def _pdf(md) -> str | None:
    """De pdf van de uitspraak: het bestand waar het archief zelf naar verwijst, anders op naam."""
    bestanden = []
    for bundel in _elementen(md, "bundles", "bundle"):
        if any(f.get("name") == "name" and f.text == "ORIGINAL" for f in bundel.findall(f"{_X}field")):
            for b in bundel.iter(f"{_X}element"):
                if b.get("name") == "bitstream":
                    v = {f.get("name"): f.text or "" for f in b.findall(f"{_X}field")}
                    if v.get("name", "").lower().endswith(".pdf") and v.get("url"):
                        bestanden.append((html.unescape(v["name"]), v["url"]))
    bedoeld = {unquote(x.rsplit("/", 1)[-1].split("?")[0]) for x in _waarden(md, "dc", "link", "judgment")}
    for naam, url in bestanden:
        if naam in bedoeld:
            return url
    return next((url for naam, url in bestanden if "judgment" in naam.lower() and not _NIET.search(naam)), None)


def lees(xml: bytes | str) -> tuple[str | None, list[opslag.Gelezen]]:
    """(resumptionToken, uitspraken) uit een OAI-antwoord in de vorm `xoai`; zaken zonder ZACC-nummer of pdf vallen weg."""
    w = ET.fromstring(xml)
    uit = []
    for rec in w.iter(f"{_O}record"):
        md = rec.find(f".//{_X}metadata")
        if md is None:
            continue
        vindplaatsen = [d.strip() for x in _waarden(md, "dc", "identifier", "citation") for d in x.split(";") if d.strip()]
        eigen = next((" ".join(m.group(0).split()) for x in vindplaatsen if (m := _ZACC.search(x))), None)
        pdf = _pdf(md)
        if not eigen or not pdf:
            continue
        handle = rec.findtext(f"{_O}header/{_O}identifier", "").rsplit(":", 1)[-1]
        uit.append(opslag.Gelezen(
            bron_id=eigen, titel=(_waarden(md, "dc", "title") or [""])[0],
            datum=opslag.datum((_waarden(md, "dc", "date", "judgment") or [None])[0]),
            zaaknummer=", ".join(_waarden(md, "dc", "identifier", "casenumber")) or None,
            samenvatting=" ".join(_waarden(md, "dc", "concourt", "synopsis")) or None,
            parallel=[x for x in vindplaatsen if not _ZACC.search(x)],
            pdf_url=pdf, bron_url=f"https://collections.concourt.org.za/handle/{handle}"))
    return (w.findtext(f".//{_O}resumptionToken") or "").strip() or None, uit


def jaarsets(xml: bytes | str) -> list[str]:
    """De sets die een jaartal als naam hebben, nieuwste jaar eerst."""
    sets = [(s.findtext(f"{_O}setName") or "", s.findtext(f"{_O}setSpec") or "") for s in ET.fromstring(xml).iter(f"{_O}set")]
    return [spec for _, spec in sorted((x for x in sets if re.fullmatch(r"\d{4}", x[0])), reverse=True)]


def lijst(c) -> Iterator[opslag.Gelezen]:
    def haal(**params) -> bytes:
        r = c.get(OAI, params=params)
        r.raise_for_status()
        return r.content

    for spec in jaarsets(haal(verb="ListSets")):
        token, jaar = lees(haal(verb="ListRecords", metadataPrefix="xoai", set=spec))
        while token:
            token, meer = lees(haal(verb="ListRecords", resumptionToken=token))
            jaar += meer
        yield from sorted(jaar, key=lambda g: (g.datum or date.min, g.bron_id), reverse=True)


def tekst(regels: list[str]) -> str | None:
    return opslag.alineas(regels, _BEGIN)


def importeer(db: Session, limiet: int | None = None, opnieuw: bool = False,
              melding: Callable[[str], None] = print, c=None, **nacht) -> opslag.Resultaat:
    return opslag.importeer(db, "ZA", "ZA-ZACC", lijst, tekst, limiet, opnieuw, melding, c, noten=True, **nacht)
