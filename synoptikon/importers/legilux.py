"""LU: Legilux, geconsolideerde Akoma Ntoso-XML uit de SPARQL-dienst.

De metadata van Legilux staan in de SPARQL-endpoint
`https://data.legilux.public.lu/sparqlendpoint` (jolux-ontologie). Per code
(`code/civil`, `code/commerce`, `code/consommation`, `code/procedure_civile`)
zoeken we de laatste consolidatie die vandaag of eerder geldt, met haar Franse
XML-manifestatie. De manifestatie is `isExemplifiedBy` met een `filestore`-pad;
robots.txt van data.legilux.public.lu sluit `/eli/*` en `/filestore/*` uit, maar
dezelfde bestanden staan onder `https://legilux.public.lu/filestore/...`
(robots.txt van legilux.public.lu staat dat toe, 18-12-2026). De metadata geven
`jolux:license` = CC BY 4.0.

Opbouw van de Akoma Ntoso-XML (CSD13): `act` › `body` met `book`, `part`,
`title`, `chapter`, `subchapter`, `section`, `subsection` als koppen en
`article` met `num`, `alinea`/`paragraph` en `content` (`p`, `ol`/`ul`, `li`,
`table`). `scl:JOLUXWork`, `scl:indexterms` en `docNumber` zijn metadata;
`heading` bij een artikel is een wijzigingsaantekening en hoort niet bij de
tekst. Artikelnummers met `scl:ids` (bijv. "Art. 9 et 10.") worden over de
afzonderlijke nummers uitgesplitst.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date
from urllib.parse import urlparse

from . import Artikel, Geparseerd, ImportOvergeslagen
from .http import client

SPARQL = "https://data.legilux.public.lu/sparqlendpoint"
FILESTORE = "https://legilux.public.lu"
WEB = "https://legilux.public.lu/eli/etat/leg/{id}"
NS = "{http://docs.oasis-open.org/legaldocml/ns/akn/3.0/CSD13}"
SCL = "{http://www.scl.lu}"
_STRUCTUUR = {"book", "part", "title", "subtitle", "chapter", "subchapter", "section", "subsection"}
_SKIP = {"noteRef", "img", "eop"}
# Verzamelbundels zoals code/communal (108 MB XML, 25-12-2026) passen niet in de geheugengrens per bron; de wetten
# erin staan ook los in het register.
MAX_XML = 40 * 1024 * 1024
_VERSIEKOP = re.compile(r"^Version \w+ applicable au \d{2}/\d{2}/\d{4}\s*:\s*", re.I)

_LAATSTE = """PREFIX jolux: <http://data.legilux.public.lu/resource/ontology/jolux#>
SELECT ?d ?f ?t WHERE {{
  ?c a jolux:Consolidation ; jolux:dateApplicability ?d ; jolux:isRealizedBy ?e .
  FILTER(CONTAINS(STR(?c), "/eli/etat/leg/{code}/"))
  ?e jolux:language <http://publications.europa.eu/resource/authority/language/FRA> ;
     jolux:isEmbodiedBy ?m ; jolux:title ?t .
  ?m jolux:format <http://publications.europa.eu/resource/authority/file-type/XML> ;
     jolux:isExemplifiedBy ?f .
}} ORDER BY DESC(?d) LIMIT 20"""


def _lokaal(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _txt(el: ET.Element | None, *, overslaan: frozenset[str] = frozenset()) -> str:
    if el is None:
        return ""
    delen: list[str] = []

    def loop(e: ET.Element) -> None:
        if not e.tag.startswith(NS):
            if e.tail:
                delen.append(e.tail)
            return
        tag = _lokaal(e.tag)
        if tag in overslaan:
            if e.tail:
                delen.append(e.tail)
            return
        if tag == "br":
            delen.append("\n")
        if e.text:
            delen.append(e.text)
        for k in e:
            loop(k)
        if e.tail:
            delen.append(e.tail)

    loop(el)
    return re.sub(r"\s+", " ", "".join(delen)).strip()


def _norm(s: str) -> str:
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    regels = [regel.strip() for regel in s.split("\n")]
    while regels and not regels[0]:
        regels.pop(0)
    while regels and not regels[-1]:
        regels.pop()
    return "\n".join(regels)


def _tekst(el: ET.Element | None) -> str:
    if el is None:
        return ""
    tag = _lokaal(el.tag)
    if not el.tag.startswith(NS) or tag in _SKIP:
        return ""
    uit = el.text or ""
    for k in el:
        uit += _tekst(k) + (k.tail or "")
    return uit


def _inhoud(el: ET.Element) -> str:
    delen: list[str] = []
    for k in el:
        if not k.tag.startswith(NS):
            continue
        tag = _lokaal(k.tag)
        if tag == "p":
            t = _norm(_tekst(k))
            if t:
                delen.append(t)
        elif tag in ("ol", "ul"):
            for li in k:
                if _lokaal(li.tag) != "li":
                    continue
                t = _norm(_tekst(li))
                if t:
                    delen.append(t)
        elif tag == "table":
            for tr in k.iter(NS + "tr"):
                cellen = [_norm(_tekst(c)) for c in tr if _lokaal(c.tag) in ("td", "th")]
                if any(cellen):
                    delen.append(" | ".join(cellen))
        else:
            t = _norm(_tekst(k))
            if t:
                delen.append(t)
    return "\n".join(delen)


def _alinea(el: ET.Element) -> str:
    inhoud = next((k for k in el if _lokaal(k.tag) == "content"), None)
    if inhoud is not None:
        return _inhoud(inhoud)
    return _inhoud(el)


def _artikel_tekst(art: ET.Element) -> str:
    blokken: list[str] = []
    for k in art:
        if not k.tag.startswith(NS):
            continue
        tag = _lokaal(k.tag)
        if tag == "alinea":
            t = _alinea(k)
            if t:
                blokken.append(t)
        elif tag == "paragraph":
            num = _txt(k.find(NS + "num"))
            binnen = []
            for a in k:
                if not a.tag.startswith(NS):
                    continue
                if _lokaal(a.tag) == "alinea":
                    t = _alinea(a)
                    if t:
                        binnen.append(t)
                elif _lokaal(a.tag) == "content":
                    t = _inhoud(a)
                    if t:
                        binnen.append(t)
            if binnen:
                blokken.append((f"{num} " if num else "") + "\n".join(binnen))
        elif tag == "content":
            t = _inhoud(k)
            if t:
                blokken.append(t)
        elif tag == "embeddedStructure":
            for a in k.iter(NS + "alinea"):
                t = _alinea(a)
                if t:
                    blokken.append(t)
    return "\n\n".join(blokken)


def _jolux(el: ET.Element, naam: str) -> str | None:
    for k in el.iter(SCL + "jolux"):
        if k.get(SCL + "name") == naam and (k.text or "").strip():
            return k.text.strip()
    return None


def _normaliseer_nummer(nr: str) -> str:
    nr = nr.strip().strip("«»\"“” ").strip()
    nr = re.sub(r"^Art\.?\s*", "", nr, flags=re.I)
    nr = nr.rstrip(".").strip()
    nr = re.sub(r"\s+", " ", nr)
    nr = re.sub(r"^([LRD])\.\s*", r"\1", nr)
    return nr.replace(" ", "")


def _nummers(art: ET.Element) -> list[str]:
    ids = art.get(SCL + "ids")
    if ids:
        uit = []
        for stuk in ids.split(";"):
            stuk = stuk.strip()
            if stuk.startswith("art_"):
                stuk = stuk[4:]
            if stuk:
                uit.append(_normaliseer_nummer(stuk))
        if uit:
            return uit
    tekst = _txt(art.find(NS + "num")) or _jolux(art, "title") or ""
    if not tekst:
        uri = art.get(SCL + "uri") or art.get("id") or ""
        m = re.search(r"art_(.+)$", uri)
        if m:
            tekst = m.group(1).replace("_", " ")
    if not tekst:
        return []
    tekst = re.sub(r"^Art\.?\s*", "", tekst.strip(), flags=re.I).rstrip(".").strip()
    if re.search(r"\bet\b", tekst):
        return [_normaliseer_nummer(deel) for deel in re.split(r"\s+et\s+", tekst) if deel.strip()]
    m = re.fullmatch(r"(\d+)([a-z]*)\s+à\s+(\d+)([a-z]*)", tekst, re.I)
    if m:
        a, b = int(m.group(1)), int(m.group(3))
        uit = [str(i) for i in range(a, b + 1)]
        if m.group(2):
            uit.append(f"{a}{m.group(2).lower()}")
        if m.group(4):
            uit.append(f"{b}{m.group(4).lower()}")
        return uit
    if m := re.fullmatch(r"(\S+?)\.?\s+à\s+(?:Art\.\s*)?(\S+)", tekst):  # "181. à Art. 192-2": bereik met tussennummers
        return [f"{_normaliseer_nummer(m.group(1))} à {_normaliseer_nummer(m.group(2))}"]
    return [_normaliseer_nummer(tekst)]


def _kop(el: ET.Element) -> str:
    num = _txt(el.find(NS + "num")).rstrip(".").strip()
    heading = _txt(el.find(NS + "heading"), overslaan=frozenset({"docNumber"})).rstrip(".").strip()
    if num and heading:
        return f"{num} · {heading}"
    return num or heading


def _versie_uit_xml(root: ET.Element) -> str | None:
    for k in root.iter(SCL + "jolux"):
        if k.get(SCL + "name") == "dateApplicability":
            m = re.match(r"(\d{4}-\d{2}-\d{2})", (k.text or "").strip())
            if m:
                return m.group(1)
    return None


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    root = ET.fromstring(data)
    act = root.find(f".//{NS}act")
    naam = act.get("name") if act is not None else None
    if not naam:
        lt = root.find(f".//{NS}longTitle/{NS}p")
        naam = _txt(lt) if lt is not None else None
    artikelen: list[Artikel] = []

    def loop(el: ET.Element, pad: list[str]) -> None:
        for k in el:
            if not k.tag.startswith(NS):
                continue
            tag = _lokaal(k.tag)
            if tag == "article":
                nummers = _nummers(k)
                tekst = _artikel_tekst(k)
                for nr in nummers:
                    artikelen.append(Artikel(nummer=nr, tekst=tekst, pad=" › ".join(pad) or None))
            elif tag in _STRUCTUUR:
                kop = _kop(k)
                loop(k, [*pad, kop] if kop else pad)
            elif tag in ("body", "embeddedStructure"):
                loop(k, pad)

    body = root.find(f".//{NS}body")
    if body is not None:
        loop(body, [])
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or naam or wet_id,
        versie=versie or _versie_uit_xml(root) or date.today().isoformat(),
        bron_url=bron_url or WEB.format(id=wet_id),
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="xml",
    )


def _bestand_url(uri: str) -> str:
    """Zelfde bestand via legilux.public.lu; data.legilux sluit /filestore/* in robots.txt uit."""
    return FILESTORE + urlparse(uri).path


def _zoek(eli: str, vandaag: date) -> tuple[str, str, str]:
    query = _LAATSTE.format(code=eli)
    with client(timeout=180.0) as c:
        r = c.get(SPARQL, params={"query": query, "format": "json"},
                  headers={"Accept": "application/sparql-results+json"})
        r.raise_for_status()
        bindings = r.json().get("results", {}).get("bindings", [])
        rijen = []
        for b in bindings:
            datum = b.get("d", {}).get("value", "")[:10]
            bestand = b.get("f", {}).get("value")
            titel = b.get("t", {}).get("value", "")
            if datum and bestand:
                rijen.append((datum, bestand, titel))
        geldig = [r for r in rijen if r[0] <= vandaag.isoformat()] or rijen
        if not geldig:
            raise ValueError(f"Geen XML-stand gevonden voor {eli}")
        datum, bestand, titel = max(geldig)
        x = c.get(_bestand_url(bestand))
        x.raise_for_status()
    return datum, titel, x.content


def haal_op(eli: str, titel: str | None = None) -> Geparseerd:
    eli = eli.strip("/")
    for voor in ("eli/etat/leg/", "etat/leg/"):
        if eli.startswith(voor):
            eli = eli[len(voor):]
    datum, bron_titel, data = _zoek(eli, date.today())
    return parse(data, eli, bron_url=WEB.format(id=eli), titel=titel or bron_titel or None, versie=datum)


def haal_stand(sleutel: str, stand) -> Geparseerd:
    """Eén tekst met de gegevens uit `legilux_register.stand()`: één verzoek, geen SPARQL-vraag per wet."""
    if "/eli/etat/adm/" in stand.uri:
        raise ImportOvergeslagen("robots.txt sluit /eli/etat/adm/ uit")
    if not stand.bestand:
        raise ImportOvergeslagen("de bron geeft geen tekst: alleen een pdf, geen XML")
    with client(timeout=180.0) as c, c.stream("GET", _bestand_url(stand.bestand)) as r:
        r.raise_for_status()
        data = bytearray()
        for stuk in r.iter_bytes():
            data += stuk
            if len(data) > MAX_XML:
                raise ImportOvergeslagen(f"verzamelbundel van meer dan {MAX_XML // 1024 // 1024} MB")
    return parse(bytes(data), sleutel, titel=_VERSIEKOP.sub("", stand.titel or "").strip() or None, versie=stand.datum)
