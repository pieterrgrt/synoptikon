"""VN: multilaterale verdragen neergelegd bij de Secretaris-Generaal (MTDSG, deel 1 van #82).

1. Lijst per hoofdstuk (I–XXIX):
   `https://treaties.un.org/Pages/Treaties.aspx?id=<id>&subid=A&clang=_en`. Elk verdrag is een link naar
   `ViewDetails.aspx?src=TREATY&mtdsg_no=<nr>&chapter=<id>&clang=_en` met de titel en plaats/datum als linktekst.
2. Per verdrag de XML (ISO-8859-1):
   `https://treaties.un.org/doc/Publication/MTDSG/Volume%20<deel>/Chapter%20<Romeins>/<nr>.en.xml`
   (deel I: hoofdstuk I–XI, deel II: hoofdstuk XII–XXIX).
   Daaruit de titel, conclusie (plaats, datum), inwerkingtreding, aantal ondertekenaars en aantal partijen.
   Ontbreekt de XML (302/404), dan blijft het bij wat de lijst gaf.
3. De deelnemerstabel (`Participants`) levert per staat de ondertekening, de ratificatie of andere slotakte
   (a = toetreding, A = aanvaarding, AA = goedkeuring, d = opvolging, s = definitieve ondertekening, c = formele
   bevestiging, P = deelneming) en datum voor tabel `Partij`. Welke kolom wat is, staat in de tabelkop: er zijn tabellen
   met en zonder kolom voor de ondertekening. Een datum tussen vierkante haken telt niet: die staat is geen partij meer.
4. Met `teksten=True` geeft de `ViewDetails`-pagina de link naar de Engelse authentieke tekst (pdf, "Certified true
   copy"); die wordt met `pdftekst.regels` op `Article N` in artikelen geknipt. Een scan zonder tekstlaag of een pdf
   zonder artikelen laat het verdrag zonder artikelen en is geen fout.

Elk verdrag wordt als `Wettekst` onder stelsel `UN` opgeslagen. De site van treaties.un.org vraagt `Crawl-delay: 2`;
`http.py` wacht daarom voor deze host minstens twee seconden.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin, urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Partij, Wettekst, now
from ..services import staten
from . import Artikel, Geparseerd, http, pdftekst, store

LIJST = "https://treaties.un.org/Pages/Treaties.aspx?id={id}&subid=A&clang=_en"
XML = "https://treaties.un.org/doc/Publication/MTDSG/Volume%20{deel}/Chapter%20{romeins}/{nr}.en.xml"
WEB = "https://treaties.un.org/Pages/ViewDetails.aspx?src=TREATY&mtdsg_no={nr}&chapter={id}&clang=_en"
ROMEINS = (
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
    "XXI", "XXII", "XXIII", "XXIV", "XXV", "XXVI", "XXVII", "XXVIII", "XXIX",
)

_MAANDEN = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}


class _Links(HTMLParser):
    """De links naar ViewDetails.aspx met hun mtdsg-nummer en linktekst."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._nr: str | None = None
        self._tekst: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href") or ""
        if "ViewDetails.aspx" not in href:
            return
        nrs = parse_qs(urlparse(href).query).get("mtdsg_no") or []
        if nrs:
            self._nr = nrs[0]
            self._tekst = []

    def handle_data(self, data):
        if self._nr is not None:
            self._tekst.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._nr is not None:
            self.links.append((self._nr, "".join(self._tekst)))
            self._nr, self._tekst = None, []


def _splits_linktekst(tekst: str) -> tuple[str, str]:
    """'<titel>. &nbsp;&nbsp;<plaats>, <d Month jjjj>' → (titel, plaats_datum)."""
    t = tekst.replace("\xa0", " ").strip()
    m = re.match(r"^(.*?)\.\s{2,}(.*)$", t, re.S)
    if m:
        titel, plaats_datum = m.group(1), m.group(2)
    else:
        titel, plaats_datum = t.rstrip("."), ""
    return re.sub(r"\s+", " ", titel).strip(), re.sub(r"\s+", " ", plaats_datum).strip()


def lijst_html(html: str) -> list[tuple[str, str, str]]:
    """Unieke (nr, titel, plaats_datum) uit één hoofdstuklijst."""
    p = _Links()
    p.feed(html)
    p.close()
    uit: list[tuple[str, str, str]] = []
    gezien: set[str] = set()
    for nr, tekst in p.links:
        if nr in gezien:
            continue
        gezien.add(nr)
        titel, plaats_datum = _splits_linktekst(tekst)
        uit.append((nr, titel, plaats_datum))
    return uit


@dataclass(frozen=True)
class Deelnemer:
    naam: str
    ondertekend: date | None
    geratificeerd: date | None
    handeling: str | None


@dataclass(frozen=True)
class Verdrag:
    titel: str
    conclusie: date | None
    inwerkingtreding: str | None
    ondertekenaars: int | None
    partijen: int | None
    deelnemers: tuple[Deelnemer, ...] = ()


def _datum(tekst: str | None) -> date | None:
    if not tekst:
        return None
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\.?\s+(\d{4})", tekst)
    if not m or m.group(2).lower() not in _MAANDEN:
        return None
    try:
        return date(int(m.group(3)), _MAANDEN[m.group(2).lower()], int(m.group(1)))
    except ValueError:
        return None


def _getal(tekst: str | None) -> int | None:
    if not tekst:
        return None
    m = re.search(r"\d[\d,. ]*", tekst)
    if not m:
        return None
    try:
        return int(re.sub(r"[^\d]", "", m.group(0)))
    except ValueError:
        return None


# Begin van de omschrijving in de kolomkop → de handeling in het Nederlands.
_HANDELINGEN = {
    "Ratification": "ratificatie",
    "Accession": "toetreding",
    "Acceptance": "aanvaarding",
    "Definitive acceptance": "aanvaarding",
    "Approval": "goedkeuring",
    "Succession": "opvolging",
    "Definitive signature": "definitieve ondertekening",
    "Formal confirmation": "formele bevestiging",
    "Participation": "deelneming",
    "Consent to be bound": "instemming",
    "Simplified procedure": "vereenvoudigde procedure",
}
# De letters voor als de kop een letter niet uitlegt.
_LETTERS = {"a": "toetreding", "A": "aanvaarding", "AA": "goedkeuring", "d": "opvolging",
            "s": "definitieve ondertekening"}
# Kolommen die een staat nog geen partij maken: voorlopige toepassing of aanvaarding, en alles wat geen slotakte is.
_GEEN_AKTE = ("Notification", "Extension", "Application", "Confirmation of signature", "Provisional", "Undertaking")
_VOETNOOT = re.compile(r"\s*<superscript>.*?</superscript>")


def _handeling(letter: str, kop: str) -> str:
    """De handeling bij de letter achter een datum (leeg = geen letter), volgens de kolomkop: "Ratification, Accession(a)"."""
    for deel in kop.split(", "):
        m = re.search(r"\((\w{1,2})\)$", deel)
        if (m.group(1) if m else "") != letter:
            continue
        for begin, handeling in _HANDELINGEN.items():
            if deel.startswith(begin):
                return handeling
    return _LETTERS.get(letter, "ratificatie")


def _slotakte(tekst: str | None, kop: str) -> tuple[date | None, str | None]:
    """Datum en Nederlandse benaming van de ratificatie of andere slotakte; `(None, None)` zonder (geldende) akte."""
    datum = None if not tekst or tekst.startswith("[") else _datum(tekst)
    if datum is None:
        return None, None
    m = re.search(r"\d\s*([A-Za-z]{1,2})\s*$", _VOETNOOT.sub("", tekst))
    return datum, _handeling(m.group(1) if m else "", kop)


def _kolommen(koppen: list[str]) -> tuple[list[int], list[int]]:
    """De kolommen (ondertekening, slotakte) volgens de tabelkop. Kolommen over iets anders (`_GEEN_AKTE`), zoals een
    kennisgeving, voorlopige toepassing of de toepassing op een gespecialiseerde organisatie, tellen niet mee."""
    ondertekening, slotakte = [], []
    for i, kop in enumerate(koppen):
        if i == 0 or kop.startswith(_GEEN_AKTE):
            continue
        (ondertekening if kop.startswith("Signature") else slotakte).append(i)
    return ondertekening, slotakte


def lees_xml(xml: bytes) -> Verdrag:
    """Leest kopgegevens en deelnemerstabel uit een MTDSG-XML."""
    root = ET.fromstring(xml)
    ext = root.find("./Treaty/Header/ExternalData")
    if ext is None:
        raise ValueError("geen Treaty/Header/ExternalData in de MTDSG-XML")

    def tekst(el: ET.Element) -> str | None:
        waarde = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
        return waarde or None

    def veld(pad: str) -> str | None:
        el = ext.find(pad)
        return tekst(el) if el is not None else None

    deelnemers = []
    for groep in root.findall("./Treaty/Participants/Table/TGroup"):
        koppen = [tekst(e) or "" for e in groep.findall("./Thead//Entry")]
        ondertekening, slotakte = _kolommen(koppen)
        for row in groep.findall("./Tbody/Rows/Row"):
            cellen = [tekst(cel) for cel in row.findall("Entry")]
            if len(cellen) != len(koppen) or not cellen[0]:
                continue
            aktes = (_slotakte(cellen[i], koppen[i]) for i in slotakte)
            geratificeerd, handeling = next((a for a in aktes if a[1]), (None, None))
            deelnemers.append(Deelnemer(
                naam=cellen[0],
                ondertekend=next((d for d in (_datum(cellen[i]) for i in ondertekening) if d), None),
                geratificeerd=geratificeerd,
                handeling=handeling,
            ))

    return Verdrag(
        titel=_VOETNOOT.sub("", veld("Titlesect") or "").strip(),
        conclusie=_datum(veld("Conclusion")),
        inwerkingtreding=veld("EIF/Labeltext"),
        ondertekenaars=_getal(veld("Status/Signatories")),
        partijen=_getal(veld("Status/Parties")),
        deelnemers=tuple(deelnemers),
    )


def _hoofdstuk(c, id: int) -> list[tuple[str, str, str]]:
    r = c.get(LIJST.format(id=id))
    r.raise_for_status()
    return lijst_html(r.content.decode("utf-8", errors="replace"))


def hoofdstuk_nummers(c=None) -> set[str]:
    """Alle mtdsg-nummers uit de 29 hoofdstuklijsten (voor de dekkingsmeting)."""
    eigen = c is None
    c = c or http.client()
    try:
        nummers: set[str] = set()
        for i in range(1, len(ROMEINS) + 1):
            nummers.update(nr for nr, _, _ in _hoofdstuk(c, i))
        return nummers
    finally:
        if eigen:
            c.close()


def _xml_verdrag(c, nr: str, hoofdstuk: int) -> Verdrag | None:
    deel = "I" if hoofdstuk <= 11 else "II"
    r = c.get(XML.format(deel=deel, romeins=ROMEINS[hoofdstuk - 1], nr=nr), follow_redirects=False)
    if 300 <= r.status_code < 400 or r.status_code == 404:
        return None
    r.raise_for_status()
    return lees_xml(r.content)


def _schrijf_partijen(db: Session, w: Wettekst, deelnemers: tuple[Deelnemer, ...], bron_url: str) -> tuple[int, int]:
    """Werk de partijen van één verdrag bij; geef (aantal partijen, onbekende namen) terug."""
    gewenst: dict[str, Deelnemer] = {}
    onbekend = 0
    for d in deelnemers:
        if d.handeling is None:  # alleen ondertekend, nog geen partij
            continue
        code = staten.code(d.naam)
        if code is None:
            onbekend += 1
            continue
        gewenst[code] = d

    bestaand = {p.stelsel_code: p for p in db.scalars(select(Partij).where(Partij.wettekst_id == w.id))}
    for code, p in bestaand.items():
        if code not in gewenst:
            db.delete(p)
    for code, d in gewenst.items():
        p = bestaand.get(code)
        if p is None:
            p = Partij(wettekst_id=w.id, stelsel_code=code)
            db.add(p)
        p.ondertekend = d.ondertekend
        p.geratificeerd = d.geratificeerd
        p.handeling = d.handeling
        p.bron_url = bron_url
        p.bijgewerkt = now()
    return len(gewenst), onbekend


class _PdfLinks(HTMLParser):
    """Links naar een pdf op de ViewDetails-pagina, met hun id en linktekst."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str, str]] = []
        self._href: str | None = None
        self._id = ""
        self._tekst: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        a = dict(attrs)
        href = a.get("href") or ""
        if ".pdf" not in href.lower():
            return
        self._href, self._id, self._tekst = href, a.get("id") or "", []

    def handle_data(self, data):
        if self._href is not None:
            self._tekst.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, " ".join(self._tekst).strip(), self._id))
            self._href, self._id, self._tekst = None, "", []


def pdf_url(html: str) -> str | None:
    """De pdf met de authentieke Engelse tekst uit een ViewDetails-pagina ("Text · Certified true copy")."""
    p = _PdfLinks()
    p.feed(html)
    p.close()
    for href, tekst, id_ in p.links:
        if "certified true copy" in tekst.lower() or "rpttext" in id_.lower():
            return urljoin("https://treaties.un.org/", href)
    return None


_ART = re.compile(r"^Article\s+(\d+[A-Za-z]?)(?:\b|$)")
_PAGINANR = re.compile(r"^\d{1,3}$")


def _tekst(regels: list[str]) -> str:
    """Regels uit een pdf tot alinea's: lege regels scheiden alinea's, afbreekstreepjes aan het regeleinde weg."""
    alineas: list[str] = []
    huidig: list[str] = []

    def voeg() -> None:
        if huidig:
            alineas.append(" ".join(huidig))
            huidig.clear()

    for regel in regels:
        if not regel:
            voeg()
            continue
        if (huidig and huidig[-1].endswith("-") and len(huidig[-1]) > 1 and huidig[-1][-2].isalpha()
                and regel[:1].islower()):
            huidig[-1] = huidig[-1][:-1] + regel
        else:
            huidig.append(regel)
    voeg()
    return "\n\n".join(alineas)


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    """Knip de tekstlaag van een verdrags-pdf op `Article N` in artikelen.

    Een scan zonder tekstlaag of een pdf zonder Article-regels geeft een lege artikellijst, geen fout.
    """
    regels = [regel.strip() for pagina in pdftekst.regels(data) for regel in pagina]
    artikelen: list[Artikel] = []
    nummer: str | None = None
    tekstregels: list[str] = []

    def beëindig() -> None:
        nonlocal nummer, tekstregels
        if nummer is not None:
            artikelen.append(Artikel(nummer=nummer, tekst=_tekst(tekstregels)))
        nummer, tekstregels = None, []

    for regel in regels:
        if _PAGINANR.fullmatch(regel):
            continue
        m = _ART.match(regel)
        if m:
            beëindig()
            nummer = m.group(1)
            rest = regel[m.end():].strip()
            tekstregels = [rest] if rest else []
        elif nummer is not None:
            tekstregels.append(regel)
    beëindig()
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=versie or "onbekend", bron_url=bron_url,
                      artikelen=artikelen, ruw=data, ruw_extensie="pdf", stijl="Art")


def _haal_tekst(c, nr: str, hoofdstuk: int, *, titel: str, versie: str) -> Geparseerd | None:
    """Zoek de pdf-link op de ViewDetails-pagina en lees de tekst daarvan."""
    r = c.get(WEB.format(nr=nr, id=hoofdstuk))
    r.raise_for_status()
    url = pdf_url(r.content.decode("utf-8", errors="replace"))
    if url is None:
        return None
    p = c.get(url)
    p.raise_for_status()
    return parse(p.content, nr, bron_url=url, titel=titel, versie=versie)


@dataclass
class Resultaat:
    bekeken: int = 0
    nieuw: int = 0
    bijgewerkt: int = 0
    fouten: int = 0
    partijen: int = 0
    onbekende_staten: int = 0
    teksten: int = 0


def importeer(db: Session, limiet: int | None = None, melding: Callable[[str], None] = print, c=None,
              teksten: bool = False) -> Resultaat:
    """Leest de MTDSG-hoofdstukken en slaat elk verdrag als `Wettekst` (stelsel UN) op.

    `teksten=True` haalt ook de authentieke Engelse pdf via de ViewDetails-pagina en knipt die in artikelen.
    Geen `mag_importeren`: treaties.un.org staat in services/gegevensbronnen.py als `onbekend` (de voorwaarden zijn
    nog niet nagelezen) en die controle zegt bij `onbekend` alleen iets over commercieel gebruik; de site vraagt wel
    om `Crawl-delay: 2`, waar `http.py` voor deze host op wacht. `limiet` begrenst het aantal verdragen.
    """
    res = Resultaat()
    eigen = c is None
    c = c or http.client()
    gezien: set[str] = set()
    try:
        for h in range(1, len(ROMEINS) + 1):
            if limiet and res.bekeken >= limiet:
                break
            try:
                verdragen = _hoofdstuk(c, h)
            except Exception as e:  # noqa: BLE001 — één kapot hoofdstuk mag de rest niet tegenhouden
                res.fouten += 1
                melding(f"  hoofdstuk {ROMEINS[h - 1]}: {e}")
                continue
            for nr, titel_lijst, _plaats_datum in verdragen:
                if nr in gezien:
                    continue
                if limiet and res.bekeken >= limiet:
                    break
                gezien.add(nr)
                res.bekeken += 1
                try:
                    v = _xml_verdrag(c, nr, h)
                    titel = (v.titel if v and v.titel else titel_lijst)
                    versie = v.conclusie.isoformat() if v and v.conclusie else "onbekend"
                    bron_url = WEB.format(nr=nr, id=h)
                    g: Geparseerd | None = None
                    if teksten:
                        try:
                            g = _haal_tekst(c, nr, h, titel=titel, versie=versie)
                        except Exception as e:  # noqa: BLE001 — zonder tekst wel de rest van het verdrag
                            res.fouten += 1
                            melding(f"  {nr} tekst: {e}")
                    bestaand = db.scalar(select(Wettekst).where(
                        Wettekst.stelsel_code == "UN", Wettekst.wet_id == nr))
                    if bestaand is None:
                        w = Wettekst(
                            stelsel_code="UN", wet_id=nr, wet=None, titel=titel, versie=versie,
                            bron_url=bron_url, bestand=None, aantal=0, kern=False, taal="en",
                        )
                        db.add(w)
                        res.nieuw += 1
                    else:
                        w = bestaand
                        w.titel, w.versie = titel, versie
                        res.bijgewerkt += 1
                    db.flush()
                    if g is not None and g.artikelen:
                        store.werk_bij(db, w, g)
                        res.teksten += 1
                    if v is not None:
                        partijen, onbekend = _schrijf_partijen(db, w, v.deelnemers, bron_url)
                        res.partijen += partijen
                        res.onbekende_staten += onbekend
                    db.commit()
                except Exception as e:  # noqa: BLE001 — één kapot verdrag mag de rest niet tegenhouden
                    db.rollback()
                    res.fouten += 1
                    melding(f"  {nr}: {e}")
                    continue
    finally:
        if eigen:
            c.close()
    return res
