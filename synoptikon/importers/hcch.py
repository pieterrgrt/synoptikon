"""HCCH: de verdragen van de Haagse Conferentie voor Internationaal Privaatrecht (hcch.net).

De Engelse tekst van elk verdrag staat op
`https://www.hcch.net/en/instruments/conventions/full-text/?cid={cid}`. De pagina is HTML met een <h2> als
"37: Convention of 30 June 2005 on Choice of Court Agreements" (nummer vóór de dubbele punt, daarna de volle
titel), daaronder de preambule, dan de artikelen en tot slot de ondertekeningsregel ("Done at …").

Opbouw van de tekst: hoofdstukken zijn gecentreerde alinea's (vaak in small-caps, bijv. "chapter i - scope and
definitions"), artikelen zijn gecentreerde alinea's "Article 2 <br /> Exclusions from scope" (soms zonder opschrift,
zoals bij de Apostille-conventie). De tekst van een artikel loopt tot de volgende Article-alinea of het volgende
kopje: elke <p> (ook binnen <blockquote>) is een eigen alinea, een <br /> binnen een alinea is een nieuwe regel.
De preambule (vóór Article 1) en het slot (ondertekening, "Done at …") vallen weg.

`lijst()` haalt de lijstpagina op en volgt de specialised-sections-pagina's één keer om alle full-text-cids te
vinden; de oude verdragen van vóór 1951 en de Principles van 2015 tellen niet mee. `versie` is de datum uit de
titel ("30 June 2005" → 2005-06-30); zonder datum "onbekend".

De statustabel (`status-table/?cid={cid}`) geeft per staat de ondertekening, de ratificatie/toetreding met haar
soort (R, A, Su, Ap, At … volgens de legenda op de pagina), de inwerkingtreding en een korte aanduiding van
voorbehouden of verklaringen. `statustabel()` leest die tabel; `importeer_partijen()` schrijft de rijen idempotent
naar tabel `Partij`.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Partij, Wettekst, now
from ..services import staten
from . import Artikel, Geparseerd
from .http import client

URL = "https://www.hcch.net/en/instruments/conventions/full-text/?cid={cid}"
STATUS = "https://www.hcch.net/en/instruments/conventions/status-table/?cid={cid}"
LIJST = "https://www.hcch.net/en/instruments/conventions"
SECTIE = "https://www.hcch.net/en/instruments/conventions/specialised-sections/"

_MAANDEN_ROMEINS = {
    "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6,
    "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12,
}
_HANDELING = {
    "r": "ratificatie", "a": "toetreding", "ap": "goedkeuring", "at": "aanvaarding",
    "su": "opvolging", "c": "voortzetting", "den": "opzegging", "o": "ondertekening",
}

_MAANDEN = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_DATUM = re.compile(r"\b(\d{1,2})\s+(" + "|".join(_MAANDEN) + r")\s+(\d{4})\b", re.I)
_ART = re.compile(r"^Article\s+([0-9A-Za-z.\-]+)\s*(.*)$", re.I)
_KOP = re.compile(r"^(?:chapter|part|title|section|annex)\b|^[IVXLC]+\.\s", re.I)
_TITEL = re.compile(r"^\s*(\d+)\s*:\s*(.+?)\s*$", re.S)


def _versie_uit_titel(titel: str) -> str:
    m = _DATUM.search(titel)
    if not m:
        return "onbekend"
    try:
        return date(int(m.group(3)), _MAANDEN[m.group(2).lower()], int(m.group(1))).isoformat()
    except ValueError:
        return "onbekend"


class _Lezer(HTMLParser):
    """Leest de titel (<h2>) en de artikelen met hun hoofdstukken uit de full-text-pagina."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.titel: str | None = None
        self.artikelen: list[Artikel] = []
        self._h2: list[str] | None = None
        self._p: list[str] | None = None
        self._align = ""
        self._hoofdstuk: str | None = None
        self._huidig: Artikel | None = None
        self._paragrafen: list[str] = []
        self._klaar = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "footer" or (tag == "div" and a.get("id") == "sidebar"):
            self._klaar = True
            return
        if self._klaar:
            return
        if tag == "h2" and self.titel is None and self._h2 is None:
            self._h2 = []
        elif tag == "p" and self._p is None:
            self._p, self._align = [], (a.get("align") or "").lower()
        elif tag == "br" and self._p is not None:
            self._p.append("\n")

    def handle_endtag(self, tag):
        if self._klaar:
            return
        if tag == "h2" and self._h2 is not None:
            self.titel = re.sub(r"\s+", " ", "".join(self._h2)).strip() or None
            self._h2 = None
        elif tag == "p" and self._p is not None:
            self._verwerk_p()
            self._p = None

    def handle_data(self, data):
        if self._klaar:
            return
        if self._h2 is not None:
            self._h2.append(data)
        if self._p is not None:
            self._p.append(data)

    def _sluit_artikel(self) -> None:
        if self._huidig is not None:
            self._huidig.tekst = "\n\n".join(self._paragrafen)
            self.artikelen.append(self._huidig)
            self._huidig, self._paragrafen = None, []

    def _nieuw_artikel(self, nummer: str, opschrift: str | None) -> None:
        self._sluit_artikel()
        self._huidig = Artikel(nummer=nummer, tekst="", opschrift=opschrift, pad=self._hoofdstuk)
        self._paragrafen = []

    def _voeg_tekst(self, tekst: str) -> None:
        if self._huidig is None:
            return
        if re.match(r"^(?:in witness whereof|done at)\b", tekst, re.I):
            if tekst[:7].lower() == "done at":
                self._sluit_artikel()
                self._klaar = True
            return
        self._paragrafen.append(tekst)

    def _verwerk_p(self) -> None:
        assert self._p is not None
        regels = [re.sub(r"\s+", " ", r.replace("\xa0", " ")).strip() for r in "".join(self._p).split("\n")]
        regels = [r for r in regels if r]
        if not regels or self._klaar:
            return
        if self._align == "center":
            # Een artikelkop staat gecentreerd; soms plakt er tekst vóór de kop in dezelfde alinea (oudere
            # verdragen), dan is dat nog de laatste alinea van het vorige artikel.
            for i, regel in enumerate(regels):
                m = _ART.match(regel)
                if m:
                    if i:
                        self._voeg_tekst("\n".join(regels[:i]))
                    rest = " ".join(x for x in (m.group(2).strip(), *regels[i + 1:]) if x).strip()
                    self._nieuw_artikel(m.group(1), rest or None)
                    return
            kop = " ".join(regels)
            if _KOP.match(kop):
                self._sluit_artikel()
                self._hoofdstuk = kop.upper()
                return
        self._voeg_tekst("\n".join(regels))


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    lezer = _Lezer()
    lezer.feed(data.decode("utf-8", "replace"))
    lezer.close()
    lezer._sluit_artikel()
    nummer: str | None = None
    volle_titel = lezer.titel or titel or wet_id
    m = _TITEL.match(volle_titel)
    if m:
        nummer, volle_titel = m.group(1), re.sub(r"\s+", " ", m.group(2)).strip()
    return Geparseerd(wet_id=wet_id, titel=volle_titel, versie=_versie_uit_titel(volle_titel),
                      bron_url=bron_url or URL.format(cid=wet_id), artikelen=lezer.artikelen,
                      ruw=data, ruw_extensie="html", afkorting=f"HCCH {nummer}" if nummer else None, stijl="Art")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(URL.format(cid=wet_id))
        r.raise_for_status()
    return parse(r.content, wet_id, URL.format(cid=wet_id), titel)


def _links(html: str) -> list[str]:
    return re.findall(r'href=["\']([^"\']+)["\']', html, re.I)


def lijst() -> set[str]:
    """Alle cids van verdragen en protocollen op hcch.net (zonder de oude verdragen van vóór 1951 en de Principles)."""
    uit: set[str] = set()
    secties: list[str] = []
    gezien: set[str] = set()
    with client(timeout=120.0) as c:
        r = c.get(LIJST)
        r.raise_for_status()
        for href in _links(r.text):
            m = re.search(r"full-text/\?cid=(\d+)", href)
            if m:
                uit.add(m.group(1))
                continue
            m = re.search(r"/en/instruments/conventions/specialised-sections/([A-Za-z0-9_-]+)", href)
            if m and m.group(1) not in gezien:
                gezien.add(m.group(1))
                # De 2015 Principles on Choice of Law zijn geen verdrag of protocol.
                if m.group(1) != "choice-of-law-principles":
                    secties.append(m.group(1))
        for naam in secties:
            r = c.get(SECTIE + naam)
            r.raise_for_status()
            for href in _links(r.text):
                m = re.search(r"full-text/\?cid=(\d+)", href)
                if m:
                    uit.add(m.group(1))
                    break
    return uit


@dataclass(frozen=True)
class PartijRegel:
    """Eén rij uit de HCCH-statustabel, nog vóór het opslaan in `Partij`."""

    staat: str
    stelsel_code: str | None
    ondertekend: date | None
    geratificeerd: date | None
    in_werking: date | None
    handeling: str | None
    voorbehouden: str | None


class _StatusLezer(HTMLParser):
    """Leest de kolommen en rijen van de statustabel."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tabellen: list[tuple[list[tuple[str, str]], list[list[tuple[str, str]]]]] = []
        self._tabel: tuple[list[tuple[str, str]], list[list[tuple[str, str]]]] | None = None
        self._thead, self._tbody = False, False
        self._rij: list[tuple[str, str]] | None = None
        self._cel: list[str] | None = None
        self._cel_titel = ""
        self._genegeerd: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self._genegeerd:
            if tag in ("sup", "script", "style") or (tag == "span" and "alleenprinten" in (a.get("class") or "").split()):
                self._genegeerd.append(tag)
            return
        if tag in ("sup", "script", "style") or (tag == "span" and "alleenprinten" in (a.get("class") or "").split()):
            self._genegeerd.append(tag)
            return
        if tag == "table":
            self._tabel = ([], [])
        elif tag == "thead":
            self._thead = True
        elif tag == "tbody":
            self._tbody = True
        elif tag == "tr":
            self._rij = []
        elif tag in ("td", "th") and self._rij is not None:
            self._cel = []
            self._cel_titel = (a.get("title") or "").strip()
        elif tag == "br" and self._cel is not None:
            self._cel.append(" ")

    def handle_endtag(self, tag):
        if self._genegeerd:
            if tag == self._genegeerd[-1]:
                self._genegeerd.pop()
            return
        if tag in ("td", "th") and self._cel is not None and self._rij is not None:
            self._rij.append((self._cel_titel, re.sub(r"\s+", " ", "".join(self._cel)).strip()))
            self._cel = None
        elif tag == "tr" and self._rij is not None:
            if self._tabel is not None:
                if self._thead:
                    self._tabel[0].extend(self._rij)
                elif self._tbody:
                    self._tabel[1].append(self._rij)
            self._rij = None
        elif tag == "thead":
            self._thead = False
        elif tag == "tbody":
            self._tbody = False
        elif tag == "table" and self._tabel is not None:
            self.tabellen.append(self._tabel)
            self._tabel = None

    def handle_data(self, data):
        if self._genegeerd:
            return
        if self._cel is not None:
            self._cel.append(data)


def _kolom(titel: str, tekst: str) -> str | None:
    t = titel.strip().lower()
    if t == "signature":
        return "sig"
    if t.startswith("ratification or accession"):
        return "ratif"
    if t == "entry into force" or t.startswith("entry into force"):
        return "eif"
    if t.startswith("ratification/approval") or t == "type":
        return "type"
    if t.startswith("reservations"):
        return "res"
    x = tekst.strip().lower()
    if x.startswith("r/a"):
        return "ratif"
    if x.startswith("eif"):
        return "eif"
    if x.startswith("type"):
        return "type"
    if x.startswith("res/"):
        return "res"
    if x.startswith("s "):
        return "sig"
    return None


def _datum(tekst: str) -> date | None:
    """Een HCCH-datum als `1-IX-2018` (Romeinse maand) naar een `date`."""
    m = re.search(r"\b(\d{1,2})-([IVXLC]+)-(\d{4})\b", (tekst or "").upper())
    if not m:
        return None
    maand = _MAANDEN_ROMEINS.get(m.group(2))
    if maand is None:
        return None
    try:
        return date(int(m.group(3)), maand, int(m.group(1)))
    except ValueError:
        return None


def _handeling(tekst: str) -> str | None:
    m = re.search(r"[A-Za-z]+", tekst or "")
    if not m:
        return None
    code = m.group(0).lower()
    return _HANDELING.get(code, m.group(0)[:30])


def statustabel(data: bytes | str, bron_url: str | None = None) -> list[PartijRegel]:
    """Leest de statustabel van één verdrag uit hcch.net."""
    tekst = data.decode("utf-8", "replace") if isinstance(data, (bytes, bytearray)) else data
    lezer = _StatusLezer()
    lezer.feed(tekst)
    lezer.close()
    tabel = next((t for t in lezer.tabellen if any(_kolom(titel, tekst) == "sig" for titel, tekst in t[0])), None)
    if tabel is None:
        return []
    koppen, rijen = tabel
    kolommen: dict[str, int] = {}
    for i, (titel, celtekst) in enumerate(koppen):
        sleutel = _kolom(titel, celtekst)
        if sleutel and sleutel not in kolommen:
            kolommen[sleutel] = i

    def cel(rij: list[tuple[str, str]], sleutel: str) -> str:
        i = kolommen.get(sleutel)
        return rij[i][1] if i is not None and i < len(rij) else ""

    uit: list[PartijRegel] = []
    for rij in rijen:
        if not rij:
            continue
        naam = rij[0][1]
        if not naam:
            continue
        voorbehouden = cel(rij, "res") or None
        uit.append(PartijRegel(
            staat=naam,
            stelsel_code=staten.code(naam),
            ondertekend=_datum(cel(rij, "sig")),
            geratificeerd=_datum(cel(rij, "ratif")),
            in_werking=_datum(cel(rij, "eif")),
            handeling=_handeling(cel(rij, "type")),
            voorbehouden=voorbehouden,
        ))
    return uit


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
    """Schrijft de statustabel van elke HCCH-wettekst in de database idempotent naar tabel `Partij`."""
    res = Resultaat()
    wetten = list(db.scalars(select(Wettekst).where(Wettekst.stelsel_code == "HCCH").order_by(Wettekst.id)))
    per_cid: dict[str, list[Wettekst]] = {}
    for w in wetten:
        per_cid.setdefault(w.wet_id, []).append(w)
    cids = [c_ for c_ in per_cid if wet_ids is None or c_ in wet_ids]
    if limiet:
        cids = cids[:limiet]
    eigen = c is None
    if eigen:
        c = client(timeout=120.0)
    try:
        for cid in cids:
            bewaak()
            res.bekeken += 1
            url = STATUS.format(cid=cid)
            try:
                r = c.get(url)
                r.raise_for_status()
                rijen = statustabel(r.content, url)
                gezien: dict[str, PartijRegel] = {}
                for regel in rijen:
                    if regel.stelsel_code is None:
                        res.overgeslagen += 1
                        melding(f"  {cid}: onbekende staat {regel.staat!r}")
                        continue
                    gezien.setdefault(regel.stelsel_code, regel)
                if not gezien:
                    # Geen leesbare tabel (andere opmaak, foutpagina): bestaande partijen niet weggooien.
                    res.fouten += 1
                    melding(f"  {cid}: geen partijen in de statustabel; niets gewijzigd")
                    continue
                for w in per_cid[cid]:
                    bestaand = {p.stelsel_code: p for p in db.scalars(select(Partij).where(Partij.wettekst_id == w.id))}
                    for code, regel in gezien.items():
                        velden = dict(ondertekend=regel.ondertekend, geratificeerd=regel.geratificeerd,
                                      in_werking=regel.in_werking, handeling=regel.handeling,
                                      voorbehouden=regel.voorbehouden, bron_url=url)
                        p = bestaand.pop(code, None)
                        if p is None:
                            db.add(Partij(wettekst_id=w.id, stelsel_code=code, **velden))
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
                melding(f"  {cid}: {type(e).__name__}: {e}")
    finally:
        if eigen:
            c.close()
    return res
