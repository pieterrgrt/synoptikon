"""BWBV: partijen bij de Nederlandse verdragen uit de Verdragenbank (verdragenbank.overheid.nl).

De Verdragenbank is de databank van het ministerie van Buitenlandse Zaken met de verdragsgegevens (ondertekening,
bekrachtiging, inwerkingtreding, opzegging) van verdragen waarbij (een deel van) het Koninkrijk partij is. Op de
pagina van elk verdrag staat onder het tabblad Partijen een HTML-tabel (`Partij`, `Ondertekening`, `Ratificatie`,
`In werking`, `Opzegging`, `Buiten werking`):
`https://verdragenbank.overheid.nl/nl/Verdrag/Details/{nummer}_p.html`.

De Verdragenbank heeft geen robots.txt (404, 19-12-2026) en de veelgestelde vragen zeggen: "De informatie die u
aantreft in de Verdragenbank is vrij van rechten." De knop "Download XML" wijst naar repository.overheid.nl, waar
robots.txt alles verbiedt (`Disallow: /`); die XML wordt dus niet gebruikt. De HTML-tabel wordt gelezen zoals bij
`hcch.py` de statustabel van hcch.net.

De koppeling van een BWBV-wettekst (`BWBV0001000`) naar het verdragsnummer (`005132`) staat in de BWBV-XML als
het attribuut `verdragnummer` op `<wetgeving>`; `bwb.parse_verdrag` geeft het mee en `Wettekst.verdragnummer`
bewaart het. Voor bestaande rijen zonder nummer haalt `importeer_partijen()` het eenmalig uit de XML op `bron_url`.
Elke taalversie van hetzelfde verdrag krijgt dezelfde partijen.
"""
from __future__ import annotations

import re
import unicodedata
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import cache
from html.parser import HTMLParser

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from ..models import Partij, Wettekst, now
from ..services import staten
from .http import client

URL = "https://verdragenbank.overheid.nl/nl/Verdrag/Details/{nr}_p.html"

_HANDELING = {
    "R": "ratificatie",  # bekrachtiging, aanvaarding, goedkeuring of kennisgeving
    "T": "toetreding",
    "VG": "opvolging",  # voortgezette gebondenheid
    "O": "ondertekening",  # zonder voorbehoud of vereiste van ratificatie
    "NB": None,  # niet bekend
}
_DATUM = re.compile(r"\b(\d{1,2})-(\d{1,2})-(\d{4})\b")
_CODE = re.compile(r"\(([A-Z]{1,2})\)")

# De Verdragenbank gebruikt Nederlandse namen; de meeste dekken de namen uit bronnen_wereld, deze wijken af.
_ALIAS = {
    "Nederlanden, het Koninkrijk der": "NL",
    "Verenigde Staten van Amerika": "US",
    "Russische Federatie": "RU",
    "Heilige Stoel": "VA",
    "Congo, Democratische Republiek": "CD",
    "Congo, Republiek": "CG",
    "Malediven": "MV",
    "Zuid-Sudan": "SS",
    "EU (Europese Unie)": "EU",
    "Saudi-Arabië": "SA",
    "Kirgistan": "KG",
    "Hongkong, Speciale Administratieve Regio": "HK",
    "Macau, Speciale Administratieve Regio": "MO",
}


def _norm(naam: str) -> str:
    tekst = unicodedata.normalize("NFKD", naam)
    tekst = "".join(c for c in tekst if not unicodedata.combining(c)).casefold().strip()
    return re.sub(r"\s+", " ", tekst)


@cache
def _namen() -> dict[str, str]:
    from . import bronnen_wereld

    return {_norm(s.naam): s.code for s in bronnen_wereld.INVENTARIS}


def code(naam: str) -> str | None:
    """Stelselcode voor een Nederlandse staatsnaam uit de Verdragenbank; `None` als die onbekend is."""
    if naam in _ALIAS:
        return _ALIAS[naam]
    return _namen().get(_norm(naam)) or staten.code(naam)


def _datum(tekst: str) -> date | None:
    m = _DATUM.search(tekst or "")
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def _handeling(tekst: str) -> str | None:
    m = _CODE.search(tekst or "")
    if not m:
        return None
    return _HANDELING.get(m.group(1))


@dataclass(frozen=True)
class PartijRegel:
    """Eén rij uit de partijentabel van de Verdragenbank, nog vóór het opslaan in `Partij`."""

    staat: str
    stelsel_code: str | None
    ondertekend: date | None
    geratificeerd: date | None
    in_werking: date | None
    handeling: str | None
    voorbehouden: str | None


class _TabelLezer(HTMLParser):
    """Leest de rijen van `<table id="partijtabel">`."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rijen: list[list[tuple[str, bool]]] = []
        self._tabel = False
        self._tbody = False
        self._rij: list[tuple[str, bool]] | None = None
        self._cel: list[str] | None = None
        self._cel_link = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self._tabel = (a.get("id") == "partijtabel")
        elif not self._tabel:
            return
        elif tag == "tbody":
            self._tbody = True
        elif tag == "tr" and self._tbody:
            self._rij = []
        elif tag in ("th", "td") and self._rij is not None:
            self._cel, self._cel_link = [], False
        elif tag == "a" and self._cel is not None:
            self._cel_link = True
        elif tag == "br" and self._cel is not None:
            self._cel.append(" ")

    def handle_endtag(self, tag):
        if tag == "table" and self._tabel:
            self._tabel = False
        elif not self._tabel:
            return
        elif tag in ("th", "td") and self._cel is not None and self._rij is not None:
            tekst = re.sub(r"\s+", " ", "".join(self._cel).replace("\xa0", " ")).strip()
            self._rij.append((tekst, self._cel_link))
            self._cel = None
        elif tag == "tr" and self._rij is not None:
            if self._rij:
                self.rijen.append(self._rij)
            self._rij = None
        elif tag == "tbody":
            self._tbody = False

    def handle_data(self, data):
        if self._tabel and self._cel is not None:
            self._cel.append(data)


_DATUMKOP = "subheading-datum-voorbehoud"
_BREUK = "\x00"  # regeleinde uit de opmaak; de regeleinden in de HTML-bron zelf zijn gewone witruimte


class _VoorbehoudLezer(HTMLParser):
    """Leest na `<h3 id="Voorbehouden">` per partij het blok `<div id="<staat>">`: `<h2>` is de staat, elke
    `<h3 class="subheading-datum-voorbehoud">` een datum, alles daarna tot de volgende datum de tekst."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blokken: list[tuple[str, list[tuple[str, str]]]] = []  # (staat, [(datum, tekst)])
        self._sectie = False
        self._diepte = 0  # diepte van <div> binnen het blok van één partij
        self._staat: list[str] = []
        self._data: list[tuple[list[str], list[str]]] = []
        self._in: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h3" and a.get("id") == "Voorbehouden":
            self._sectie = True
        elif not self._sectie:
            return
        elif not self._diepte:
            if tag == "div" and a.get("id"):
                self._diepte, self._staat, self._data, self._in = 1, [], [], None
        elif tag == "h2":
            self._in = self._staat
        elif tag == "h3" and _DATUMKOP in (a.get("class") or "").split():
            self._data.append(([], []))
            self._in = self._data[-1][0]
        else:
            if tag == "div":
                self._diepte += 1
            if tag in ("br", "p", "li", "div", "tr") and self._in is not None:
                self._in.append(_BREUK)

    def handle_endtag(self, tag):
        if not self._diepte:
            return
        if tag == "h2":
            self._in = None
        elif tag == "h3":
            self._in = self._data[-1][1] if self._data else None
        elif tag in ("p", "li", "tr") and self._in is not None:
            self._in.append(_BREUK)
        elif tag == "div":
            self._diepte -= 1
            if not self._diepte:
                delen = [(_plat(d), _plat(t)) for d, t in self._data]
                self.blokken.append((_plat(self._staat), [(d, t) for d, t in delen if t]))

    def handle_data(self, data):
        if self._diepte and self._in is not None:
            self._in.append(data)


def _plat(stukken: list[str]) -> str:
    """Platte tekst: witruimte samengevouwen, één regel per alinea of `<br>`, zonder lege regels."""
    regels = (" ".join(r.split()) for r in "".join(stukken).split(_BREUK))
    return "\n".join(r for r in regels if r)


def voorbehoudteksten(data: str) -> dict[str, str]:
    """Stelselcode → voorbehouden, verklaringen en bezwaren in de taal van de bron; per datum een alinea."""
    lezer = _VoorbehoudLezer()
    lezer.feed(data)
    lezer.close()
    uit: dict[str, list[str]] = {}
    for staat, delen in lezer.blokken:
        if (c := code(staat)) and delen:
            uit.setdefault(c, []).extend(f"{datum}\n{tekst}" for datum, tekst in delen)
    return {c: "\n\n".join(v) for c, v in uit.items()}


def statustabel(data: bytes | str, bron_url: str | None = None) -> list[PartijRegel]:
    """Leest de partijentabel van één verdrag uit de Verdragenbank."""
    tekst = data.decode("utf-8", "replace") if isinstance(data, (bytes, bytearray)) else data
    lezer = _TabelLezer()
    lezer.feed(tekst)
    lezer.close()
    teksten = voorbehoudteksten(tekst)
    uit: list[PartijRegel] = []
    for rij in lezer.rijen:
        if len(rij) < 4 or not rij[0][0]:
            continue
        naam, heeft_link = rij[0]
        ratificatie = rij[2][0] if len(rij) > 2 else ""
        uit.append(PartijRegel(
            staat=naam,
            stelsel_code=code(naam),
            ondertekend=_datum(rij[1][0]),
            geratificeerd=_datum(ratificatie),
            in_werking=_datum(rij[3][0]),
            handeling=_handeling(ratificatie),
            voorbehouden=teksten.get(code(naam)) or ("voorbehoud" if heeft_link else None),
        ))
    return uit


def verdragnummer_uit_xml(data: bytes) -> str | None:
    """Het Verdragenbank-nummer uit de `<wetgeving verdragnummer="…">` van een BWBV-toestand."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    for el in root.iter():
        if el.get("verdragnummer"):
            return el.get("verdragnummer").strip() or None
    return None


@dataclass
class Resultaat:
    bekeken: int = 0
    nieuw: int = 0
    bijgewerkt: int = 0
    verwijderd: int = 0
    overgeslagen: int = 0
    fouten: int = 0


def importeer_partijen(db: Session, limiet: int | None = None, melding: Callable[[str], None] = print,
                       c=None, wet_ids: set[str] | None = None,
                       bewaak: Callable[[], None] = lambda: None) -> Resultaat:
    """Schrijft de partijen bij elke BWBV-wettekst in de database idempotent naar tabel `Partij`, en bij hetzelfde verdrag
    onder stelsel RVE (Raad van Europa). `wet_ids` zijn BWBV-id's."""
    from . import rve

    res = Resultaat()
    onbekend: set[str] = set()
    wetten = list(db.scalars(select(Wettekst).where(or_(and_(Wettekst.stelsel_code == "NL", Wettekst.wet_id.like("BWBV%")),
                                                        Wettekst.stelsel_code == "RVE")).order_by(Wettekst.id)))
    per_basis: dict[str, list[Wettekst]] = {}
    for w in wetten:
        basis = rve.bwbv_id(w.wet_id) if w.stelsel_code == "RVE" else w.wet_id.split(".", 1)[0]
        if basis:
            per_basis.setdefault(basis, []).append(w)
    basisgroepen = [(b, g) for b, g in per_basis.items() if wet_ids is None or b in wet_ids]
    if limiet:
        basisgroepen = basisgroepen[:limiet]
    eigen = c is None
    if eigen:
        c = client(timeout=120.0)
    try:
        for basis, groep in basisgroepen:
            bewaak()
            if any(w.verdragnummer for w in groep):
                nr = next(w.verdragnummer for w in groep if w.verdragnummer)
                for w in groep:
                    if not w.verdragnummer:
                        w.verdragnummer = nr
                continue
            url = next((w.bron_url for w in groep if w.bron_url), None)
            if not url:
                continue
            try:
                r = c.get(url)
                r.raise_for_status()
                nr = verdragnummer_uit_xml(r.content)
            except Exception as e:  # noqa: BLE001 — één kapot verdrag mag de rest niet tegenhouden
                res.fouten += 1
                melding(f"  {basis}: {type(e).__name__}: {e}")
                continue
            if nr:
                for w in groep:
                    w.verdragnummer = nr
                db.commit()  # per verdrag: een ronde die hier stopt, houdt wat al is opgezocht
        db.commit()

        per_nummer: dict[str, list[Wettekst]] = {}
        for _basis, groep in basisgroepen:
            for w in groep:
                if w.verdragnummer:
                    per_nummer.setdefault(w.verdragnummer, []).append(w)
        for nr, groep in per_nummer.items():
            bewaak()
            res.bekeken += 1
            url = URL.format(nr=nr)
            try:
                r = c.get(url)
                r.raise_for_status()
                rijen = statustabel(r.content, url)
                gezien: dict[str, PartijRegel] = {}
                for regel in rijen:
                    if regel.stelsel_code is None:
                        res.overgeslagen += 1
                        onbekend.add(regel.staat)
                        continue
                    gezien.setdefault(regel.stelsel_code, regel)
                if not gezien and b'id="verdrag-tekst"' in r.content and b'id="partijtabel"' not in r.content:
                    continue  # een gewone verdragspagina zonder partijentabel (veel bilaterale verdragen): geen fout
                if not gezien:
                    # Geen leesbare tabel (andere opmaak, foutpagina): bestaande partijen niet weggooien.
                    res.fouten += 1
                    melding(f"  {nr}: geen partijen in de partijentabel; niets gewijzigd")
                    continue
                for w in groep:
                    bestaand = {p.stelsel_code: p for p in db.scalars(select(Partij).where(Partij.wettekst_id == w.id))}
                    for code_, regel in gezien.items():
                        velden = dict(ondertekend=regel.ondertekend, geratificeerd=regel.geratificeerd,
                                      in_werking=regel.in_werking, handeling=regel.handeling,
                                      voorbehouden=regel.voorbehouden, bron_url=url)
                        p = bestaand.pop(code_, None)
                        if p is None:
                            db.add(Partij(wettekst_id=w.id, stelsel_code=code_, **velden))
                            res.nieuw += 1
                        elif any(getattr(p, k) != v for k, v in velden.items()):
                            for k, v in velden.items():
                                setattr(p, k, v)
                            p.bijgewerkt = now()
                            res.bijgewerkt += 1
                    for p in bestaand.values():
                        db.delete(p)
                        res.verwijderd += 1
                db.commit()
            except Exception as e:  # noqa: BLE001 — één kapot verdrag of netwerkfout mag de rest niet tegenhouden
                db.rollback()
                res.fouten += 1
                melding(f"  {nr}: {type(e).__name__}: {e}")
    finally:
        if eigen:
            c.close()
    if res.overgeslagen:
        melding(f"  {res.overgeslagen} partijregels zonder stelselcode overgeslagen ({len(onbekend)} namen)")
    return res
