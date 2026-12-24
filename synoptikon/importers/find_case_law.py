"""Uitspraken van Find Case Law (The National Archives, Engeland en Wales).

Bevindingen van 23-12-2026:

* Licentie (`https://caselaw.nationalarchives.gov.uk/when-you-need-permission`): de meeste vormen van hergebruik
  vallen onder de Open Justice Licence (ook commercieel), maar computationele analyse — programmatisch in bulk
  zoeken, tekstontsluiting, NLP, bulk-extractie, AI-training, vectordata- en classificatiediensten — mag pas na
  een vergunning. De vergunning is gratis aan te vragen via Find Case Law; contact:
  caselawlicence@nationalarchives.gov.uk. Tot de vergunning er is, staat de bron in `services/gegevensbronnen.py`
  op `vergunning` en geeft `mag_importeren` dus `False`; `importeer` haalt dan niets op en doet geen enkel verzoek.
* API (`https://nationalarchives.github.io/ds-find-caselaw-docs/public`, OpenAPI `public_api.yml`, v0.6.0):
  de Atom-feed is `GET /atom.xml` met per hof `court=<code>` (o.a. `uksc`, `ukpc`, `ewca/civ`, `ewhc/ch`; ook
  de XML-courtcodes zoals `EWHC-Family` worden geaccepteerd) en `page=`; standaard 50 per pagina en gesorteerd op
  datum (nieuwste eerst). Elke `entry` heeft `<title>`, `<published>` (de uitspraakdatum), een
  `<link rel="alternate" href="…">` naar de pagina en een `<link rel="alternate" type="application/akn+xml">`
  naar `/…/data.xml`. De identificatie staat in `<tna:identifier type="ukncn">` (neutrale citatie, bijv.
  `[2020] UKSC 1`) en `<tna:identifier type="fclid">`. Per uitspraak geeft `/{document_uri}/data.xml` de tekst
  als Akoma Ntoso/LegalDocML-XML: meta met `<FRBRname value="…">` (zaaknaam), `<FRBRdate name="judgment">` en
  `<uk:cite>` (neutrale citatie); de alinea's zijn `<paragraph>`-knopen onder `<judgmentBody>/<decision>` met
  `<num>` (`1.`, `2.` …) en `<content>`. Verwijzingen naar andere uitspraken staan in de alinea's als neutrale
  citatie. Rate limit: 1.000 verzoeken per 5 minuten per IP (HTTP 429); de beleefde client in `http.py` wacht en
  herhaalt, en de teller blijft ruim onder de limiet.
* `robots.txt` (23-12-2026): `User-Agent: *` heeft `Allow: /`; alleen genoemde AI-crawlers (GPTBot, ClaudeBot,
  Google-Extended, PerplexityBot enz.) krijgen `Disallow: /`. User-Agent van Synoptikon is toegestaan.

Elke uitspraak wordt een `Uitspraak` onder stelsel `EN` met de gerechten `EN-UKSC`, `EN-UKPC`, `EN-EWCA` of
`EN-EWHC`, de tekst als alinea's met `[n]`-nummers zoals in het origineel, en zijn verwijzingen
(`services/uitspraken.py`): `verwijzingen_van(tekst, "EN", eigen=bron_id)`, bewaren en `koppel`. Wat er al staat,
wordt overgeslagen tenzij `opnieuw`. `--hof` kiest één feed (standaard `uksc`); `sinds` filtert op uitspraakdatum
(`<published>`, de feed is nieuwste eerst). De HTTP-client is beleefd (zie `http.py`).
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Uitspraak, now
from ..services import gegevensbronnen, gerechten
from ..services import uitspraken as dienst
from . import http

FEED = "https://caselaw.nationalarchives.gov.uk/atom.xml"
WEB = "https://caselaw.nationalarchives.gov.uk"
GEEN_VERGUNNING = "Find Case Law: vergunning voor computationele analyse ontbreekt (zie services/gegevensbronnen.py)"
# Geaccepteerde hof-codes in de Atom-feed. EWHC mag met elke kamerindeling (`ewhc/ch`, `ewhc/fam`, …).
HOVEN = ("uksc", "ukpc", "ewca/civ", "ewca/crim", "ewhc")
NACHT_HOVEN = ("uksc", "ukpc", "ewca/civ", "ewhc")  # de feed per hof voor de nachtronde

_ATOM = "{http://www.w3.org/2005/Atom}"
_TNA = "{https://caselaw.nationalarchives.gov.uk}"


def _lokaal(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _tekst(el) -> str:
    if el is None:
        return ""
    return re.sub(r"\s+", " ", " ".join(el.itertext())).strip()


def _datum(waarde: str | None) -> date | None:
    if not waarde:
        return None
    try:
        return date.fromisoformat(waarde.strip()[:10])
    except ValueError:
        return None


def hof_code(hof: str) -> str:
    """Normaliseert een hof-code uit de CLI/feed (`uksc`, `ewhc/ch` …) en weigert onbekende."""
    h = (hof or "").strip().strip("/").lower()
    if h in ("uksc", "ukpc", "ewca/civ", "ewca/crim", "ewhc") or (h.startswith("ewhc/") and len(h) > 5):
        return h
    raise ValueError(f"onbekend hof voor Find Case Law: {hof!r} (kies uit {' · '.join(HOVEN)} of ewhc/<kamer>)")


def gerecht_code(hof: str) -> str:
    """Feed/CLI-hof → gerecht in services/gerechten.py."""
    h = hof_code(hof)
    if h == "uksc":
        return "EN-UKSC"
    if h == "ukpc":
        return "EN-UKPC"
    if h.startswith("ewca/"):
        return "EN-EWCA"
    return "EN-EWHC"


def _gerecht_uit_uri(uri: str | None) -> str | None:
    if not uri:
        return None
    pad = urlparse(uri).path
    m = re.search(r"/(uksc|ukpc|ewca|ewhc)(?:/|$)", pad)
    if not m:
        return None
    return {"uksc": "EN-UKSC", "ukpc": "EN-UKPC", "ewca": "EN-EWCA", "ewhc": "EN-EWHC"}[m.group(1)]


@dataclass
class Gelezen:
    bron_id: str
    titel: str | None
    datum: date | None
    gerecht_code: str | None
    bron_url: str | None
    xml_url: str | None = None
    tekst: str | None = None


def citatie(g: Gelezen) -> str:
    """'FMX Food Merchants … v Commissioners for HMRC [2020] UKSC 1' (zaaknaam + neutrale citatie)."""
    return f"{g.titel} {g.bron_id}" if g.titel else g.bron_id


def _parse_feed(xml: bytes | str, hof: str) -> tuple[bool, list[Gelezen]]:
    """(heeft een volgende pagina, entries) uit een Atom-feed van Find Case Law."""
    h = hof_code(hof)
    gc = gerecht_code(h)
    w = ET.fromstring(xml)
    volgende = any(l.get("rel") == "next" for l in w.findall(f"{_ATOM}link"))
    uit: list[Gelezen] = []
    for e in w.findall(f"{_ATOM}entry"):
        bron_id = None
        for i in e.findall(f"{_TNA}identifier"):
            if i.get("type") == "ukncn" and (t := _tekst(i)):
                bron_id = t
                break
        xml_url = bron_url = None
        for l in e.findall(f"{_ATOM}link"):
            if l.get("rel") != "alternate":
                continue
            soort = l.get("type") or ""
            if soort == "application/akn+xml":
                xml_url = (l.get("href") or "").strip() or None
            elif not soort and not bron_url:
                bron_url = (l.get("href") or "").strip() or None
        if not bron_id or not xml_url:
            continue
        titel = _tekst(e.find(f"{_ATOM}title")) or None
        datum = _datum(e.findtext(f"{_ATOM}published")) or _datum(e.findtext(f"{_ATOM}updated"))
        uit.append(Gelezen(bron_id, titel, datum, gc, bron_url, xml_url))
    return volgende, uit


def lees_feed(xml: bytes | str, hof: str) -> list[Gelezen]:
    """De entries uit een Atom-feed (lijst, hoogstens één pagina) voor `hof`."""
    return _parse_feed(xml, hof)[1]


def _alineas(root) -> list[str]:
    """De genummerde alinea's uit `<judgmentBody>`, zonder de ingebedde geciteerde alinea's."""
    body = next((e for e in root.iter() if _lokaal(e.tag) == "judgmentBody"), None)
    if body is None:
        return []

    def loop(el):
        for kind in el:
            naam = _lokaal(kind.tag)
            if naam == "embeddedStructure":
                continue  # geciteerde wetsbepalingen en arresten horen bij de bovenliggende alinea
            if naam == "paragraph":
                tekst = _alinea(kind)
                if tekst:
                    yield tekst
                continue
            yield from loop(kind)

    return list(loop(body))


def _alinea(el) -> str | None:
    num = next((c for c in el if _lokaal(c.tag) == "num"), None)
    content = next((c for c in el if _lokaal(c.tag) == "content"), None)
    tekst = _tekst(content if content is not None else el)
    if not tekst:
        return None
    nummer = _tekst(num).strip().strip("()").rstrip(".").strip() if num is not None else ""
    return f"[{nummer}] {tekst}" if nummer else tekst


def lees(xml: bytes | str, *, bron_id: str | None = None, titel: str | None = None, datum: date | None = None,
         bron_url: str | None = None, hof: str | None = None) -> Gelezen | None:
    """Leest één LegalDocML/Akoma Ntoso-uitspraak uit Find Case Law; `None` zonder neutrale citatie."""
    root = ET.fromstring(xml)
    xml_bron_id = xml_titel = None
    xml_datum: date | None = None
    uris: list[str] = []
    for el in root.iter():
        naam = _lokaal(el.tag)
        if naam == "judgmentBody":
            break
        if naam == "cite" and xml_bron_id is None:
            t = _tekst(el)
            if re.search(r"\[\d{4}\]", t):
                xml_bron_id = t
        elif naam == "neutralCitation" and not xml_bron_id:
            t = _tekst(el)
            if t:
                xml_bron_id = t
        elif naam == "FRBRname" and xml_titel is None:
            xml_titel = (el.get("value") or _tekst(el)).strip() or None
        elif naam == "FRBRdate" and xml_datum is None and el.get("name") == "judgment":
            xml_datum = _datum(el.get("date"))
        elif naam == "FRBRuri" and (v := (el.get("value") or "").strip()):
            uris.append(v)
    if xml_datum is None:
        docdate = next((e for e in root.iter() if _lokaal(e.tag) == "docDate" and e.get("date")), None)
        if docdate is not None:
            xml_datum = _datum(docdate.get("date"))
    xml_url = next((u for u in uris if "/id/" in u), None)
    if bron_url is None and xml_url:
        bron_url = xml_url.replace("/id/", "/", 1)
    gc = gerecht_code(hof) if hof else _gerecht_uit_uri(xml_url or bron_url)
    final_id = bron_id or xml_bron_id
    if not final_id:
        return None
    tekst = "\n\n".join(_alineas(root)) or None
    return Gelezen(final_id, titel or xml_titel, xml_datum or datum, gc, bron_url,
                   tekst=tekst)


def bewaar(db: Session, g: Gelezen) -> Uitspraak:
    u = db.scalar(select(Uitspraak).where(Uitspraak.bron_id == g.bron_id)) or Uitspraak(bron_id=g.bron_id, stelsel_code="EN")
    u.gerecht_code = g.gerecht_code
    u.citatie = citatie(g)
    u.datum = g.datum
    u.titel = g.titel
    u.tekst = g.tekst
    u.taal = "en"
    u.bron_url = g.bron_url
    u.opgehaald = now()
    db.add(u)
    db.flush()
    vw = dienst.verwijzingen_van(g.tekst or "", "EN", eigen=g.bron_id)
    dienst.bewaar_verwijzingen(db, u, vw)
    dienst.koppel(db, u)
    return u


@dataclass
class Resultaat:
    totaal_bron: int | None = None
    bekeken: int = 0
    nieuw: int = 0
    overgeslagen: int = 0
    fouten: int = 0


def lijst(c, hof: str = "uksc", sinds: date | None = None, limiet: int | None = None) -> Iterator[Gelezen]:
    """Entries uit de Atom-feed van `hof`, nieuwste eerst; `sinds` filtert op uitspraakdatum (`published`)."""
    h = hof_code(hof)
    if not gegevensbronnen.mag_importeren(FEED):
        raise RuntimeError(GEEN_VERGUNNING)
    pagina, gezien = 1, 0
    while True:
        r = c.get(FEED, params={"court": h, "page": pagina})
        r.raise_for_status()
        volgende, entries = _parse_feed(r.content, h)
        if not entries:
            return
        nieuwer = False
        for g in entries:
            if sinds and g.datum and g.datum < sinds:
                continue
            nieuwer = True
            yield g
            gezien += 1
            if limiet and gezien >= limiet:
                return
        if (sinds and not nieuwer) or not volgende:
            return
        pagina += 1


def haal_xml(c, url: str) -> bytes:
    """De Akoma Ntoso-XML van één uitspraak."""
    if not gegevensbronnen.mag_importeren(url):
        raise RuntimeError(GEEN_VERGUNNING)
    r = c.get(url)
    r.raise_for_status()
    return r.content


def importeer(db: Session, hof: str = "uksc", sinds: date | None = None, limiet: int | None = None,
              opnieuw: bool = False, melding: Callable[[str], None] = print, c=None) -> Resultaat:
    """Uitspraken van `hof` uit Find Case Law inlezen; zonder vergunning 0 opgehaald en geen verzoek."""
    h = hof_code(hof)
    if not gegevensbronnen.mag_importeren(FEED):
        melding(GEEN_VERGUNNING)
        return Resultaat()
    gerechten.zorg(db)
    db.commit()
    res = Resultaat()
    eigen = c is None
    c = c or http.client()
    try:
        # Een leading case uit de seed heeft alleen metadata: die krijgt hier alsnog haar tekst.
        bestaand = set(db.scalars(select(Uitspraak.bron_id).where(Uitspraak.stelsel_code == "EN", Uitspraak.tekst.is_not(None))))
        for g in lijst(c, h, sinds=sinds, limiet=limiet):
            res.bekeken += 1
            if g.bron_id in bestaand and not opnieuw:
                res.overgeslagen += 1
                continue
            try:
                xml = haal_xml(c, g.xml_url or f"{WEB}/{g.bron_id}")
                u = lees(xml, bron_id=g.bron_id, titel=g.titel, datum=g.datum, bron_url=g.bron_url, hof=h)
                if u is None:
                    raise ValueError("geen neutrale citatie in het document")
                bewaar(db, u)
                bestaand.add(u.bron_id)
                res.nieuw += 1
            except Exception as e:  # noqa: BLE001 — één kapotte uitspraak mag de rest niet tegenhouden
                db.rollback()
                res.fouten += 1
                melding(f"  {g.bron_id}: {e}")
                continue
            db.commit()  # per uitspraak
            if res.nieuw % 50 == 0:
                melding(f"  {res.bekeken} bekeken, {res.nieuw} nieuw")
        db.commit()
    finally:
        if eigen:
            c.close()
    return res
