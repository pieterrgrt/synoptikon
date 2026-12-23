"""NZ: New Zealand Legislation (legislation.govt.nz), PCO-XML per sectie.

De openbare XML van het Parlementair Adviesbureau (PCO) staat per act op
`https://www.legislation.govt.nz/{type}/{subtype}/{jaar}/{nr}/en/latest.xml`
(of met een datum in plaats van `latest`); de officiële API
(`https://api.legislation.govt.nz/v0/`) levert dezelfde gegevens en vraagt een
sleutel. De XML is de geconsolideerde stand (`date.as.at`); het register
(`legislation_nz_register`) gebruikt de API-lijst van geldende principal Acts.

Opbouw van de XML: `<act>` met attributen `year`, `act.no`, `date.as.at`,
`date.first.valid`, `date.assent`; `<cover><title>`; `<body>` met `<prov>`
(sectie: `<label>`, `<heading>`, `<prov.body>`), gegroepeerd in `<part>` en
`<subpart>` (elk met `<label>` en `<heading>`), en losse `<crosshead>`-koppen.
De koppen van Part/Subpart/Crosshead vormen samen het `pad` van elke sectie
(`Part 1 Machinery › Odds and ends`). De tekst van een sectie komt uit
`<prov.body>`: elke subsection op een eigen regel met `(1)`, geneste
`label-para`/`def-para` ingesprongen met `(a)`; inline elementen zoals
`<emphasis>`, `<citation>` en `<extref>` worden gewone tekst. `<notes>`
(wijzigingsgeschiedenis) en `<schedule.group>` (bijlagen, waaronder de High
Court Rules in schedule 2 van de Senior Courts Act 2016) vallen weg: de
nummering van bijlageclausules valt niet samen met de sectienummering.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from . import Artikel, Geparseerd
from .http import client

XML = "https://www.legislation.govt.nz/{id}/en/latest.xml"
WEB = "https://www.legislation.govt.nz/{id}/en/latest/"
_WEG = {"notes", "history", "cf", "contents", "toc"}
_BLOKKEN = {
    "prov.body", "subprov", "label-para", "def-para", "para", "text",
    "table", "legtable", "form", "eqn", "variable-def", "term.list",
    "quote.in", "example", "editorial-note", "prov", "clause", "item", "schedule",
}


def _id_pad(wet_id: str) -> str:
    """`act_public_2017_5` (API work_id) of `act/public/2017/5` → `act/public/2017/5`."""
    if "/" in wet_id:
        return wet_id.strip("/")
    delen = wet_id.split("_")
    if len(delen) >= 4:
        return "/".join(delen[:4])
    return wet_id.strip("/")


def _inline(el: ET.Element | None) -> str:
    if el is None:
        return ""
    delen: list[str] = []

    def loop(e: ET.Element) -> None:
        if e.tag in _WEG:
            return
        if e.text:
            delen.append(e.text)
        for k in e:
            loop(k)
            if k.tail:
                delen.append(k.tail)

    loop(el)
    return re.sub(r"\s+", " ", "".join(delen)).strip()


def _blok(el: ET.Element, diepte: int = 0) -> list[str]:
    tag = el.tag
    if tag in _WEG:
        return []
    if tag in ("subprov", "label-para", "def-para", "clause", "item"):
        label_el = el.find("label")
        label = _inline(label_el) if label_el is not None else ""
        skip = {label_el} if label_el is not None else set()
        heading_el = el.find("heading")
        if heading_el is not None:
            skip.add(heading_el)
        binnen = _gemengd(el, diepte + 1, skip)
        if label:
            if binnen:
                eerste = binnen[0].lstrip()
                return ["    " * diepte + f"({label}) {eerste}", *binnen[1:]]
            return ["    " * diepte + f"({label})"]
        return binnen
    if tag in _BLOKKEN:
        return _gemengd(el, diepte)
    t = _inline(el)
    return ["    " * diepte + t] if t else []


def _gemengd(el: ET.Element, diepte: int = 0, skip: set[ET.Element] | None = None) -> list[str]:
    skip = skip or set()
    regels: list[str] = []
    buffer: list[str] = []

    def leeg() -> None:
        t = re.sub(r"\s+", " ", "".join(buffer)).strip()
        buffer.clear()
        if t:
            regels.append("    " * diepte + t)

    if el.text and el.text.strip():
        buffer.append(el.text)
    for k in el:
        if k in skip:
            pass
        elif k.tag in _BLOKKEN or k.tag in _WEG:
            leeg()
            regels.extend(_blok(k, diepte))
        else:
            buffer.append(_inline(k))
        if k.tail and k.tail.strip():
            buffer.append(k.tail)
    leeg()
    return regels


def _tekst(el: ET.Element | None) -> str:
    return _inline(el) if el is not None else ""


def _kop(el: ET.Element) -> str:
    naam = el.tag.capitalize()
    label = _tekst(el.find("label"))
    heading = _tekst(el.find("heading"))
    return " ".join(x for x in (naam, label, heading) if x)


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    root = ET.fromstring(data)
    if titel is None:
        titel = _tekst(root.find("cover/title")) or wet_id
    versie = (root.get("date.as.at") or root.get("date.first.valid") or root.get("date.assent")
              or "onbekend")
    artikelen: list[Artikel] = []
    gezien: set[str] = set()

    def loop(el: ET.Element, pad: list[str]) -> None:
        huidig = list(pad)
        for k in el:
            if k.tag == "schedule.group" or k.tag in _WEG or k.tag == "contents":
                continue
            if k.tag in ("part", "subpart"):
                kop = _kop(k)
                loop(k, [*pad, kop] if kop else pad)
                huidig = list(pad)
            elif k.tag == "crosshead":
                t = _tekst(k)
                huidig = [*pad, t] if t else list(pad)
            elif k.tag == "prov":
                label_el = k.find("label")
                nr = _tekst(label_el)
                if not nr or nr in gezien:
                    continue
                gezien.add(nr)
                opschrift = _tekst(k.find("heading")) or None
                body = k.find("prov.body")
                regels = _blok(body, 0) if body is not None else []
                tekst = "\n".join(regels)
                if not tekst and k.get("deletion-status") == "repealed":
                    tekst = "(repealed)"
                artikelen.append(Artikel(nummer=nr, tekst=tekst, opschrift=opschrift,
                                         pad=" › ".join(huidig) or None))

    body = root.find("body")
    if body is not None:
        loop(body, [])
    pad_id = _id_pad(wet_id)
    return Geparseerd(wet_id=wet_id, titel=titel, versie=versie,
                      bron_url=bron_url or WEB.format(id=pad_id), artikelen=artikelen,
                      ruw=data, ruw_extensie="xml")


def _haal(url: str) -> bytes:
    with client(timeout=120.0) as c:
        r = c.get(url)
    if r.headers.get("x-amzn-waf-action"):  # AWS WAF wil dat een browser bewijst geen programma te zijn: niet omzeilen
        raise RuntimeError(f"{url}: geweigerd door de controle op automatische verzoeken van legislation.govt.nz "
                           f"(AWS WAF, HTTP {r.status_code})")
    if r.status_code != 200 or not r.content.strip():
        raise RuntimeError(f"{url}: geen XML (HTTP {r.status_code})")
    return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """`wet_id`: API-work_id ('act_public_2017_5') of website-pad ('act/public/2017/5')."""
    pad_id = _id_pad(wet_id)
    url = XML.format(id=pad_id)
    return parse(_haal(url), wet_id, bron_url=WEB.format(id=pad_id), titel=titel)
