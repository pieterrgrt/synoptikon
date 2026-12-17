"""Arresten van het Internationaal Gerechtshof (icj-cij.org), alleen de metadata.

1. `list-of-all-cases`: alle zaken (inhoudelijke en advieszaken), elk met een link `case/<n>` en de zaaknaam.
2. `case/<n>/judgments`: de arresten van die zaak, elk als kop "Judgment of …" met pdf-links. Alleen het arrest zelf
   wordt meegenomen (`…-jud-XX-00-en.pdf`); de opinies (`-XX-01-en`, `-02-en` …), andere talen (`-fr`, `-bi`) en
   beschikkingen (`-ord-…`) niet.

Er is nog geen pdf-parser: van elk arrest worden alleen zaaknaam, datum, zaaknummer en de link naar de Engelse pdf
bewaard; de tekst blijft leeg. Bestaande `bron_id`'s worden overgeslagen tenzij `opnieuw`. De HTTP-client is beleefd
(één verzoek per seconde per host, zie http.py).

Geen `mag_importeren`-controle: de bron staat in gegevensbronnen.py op `onbekend` (de voorwaarden moeten nog nagelezen
worden) en de importeur haalt alleen metadata op voor eigen studie. De toelichting daar zegt dat ook.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from html import unescape
from html.parser import HTMLParser

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Uitspraak, now
from ..services import gerechten
from . import http

BASIS = "https://www.icj-cij.org"
LIJST = f"{BASIS}/list-of-all-cases"
ARRESTEN = f"{BASIS}/case/{{n}}/judgments"
_MAANDEN = ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
            "november", "december")

# https://www.icj-cij.org/sites/default/files/case-related/<n>/<n>-<jjjjmmdd>-jud-<XX>-00-en.pdf
_PDF = re.compile(
    r"https?://www\.icj-cij\.org/sites/default/files/case-related/(\d+)/"
    r"(\d+)-(\d{8})-jud-(\d{2})-00-en\.pdf"
)
_CASE_LINK = re.compile(r"^(?:https?://www\.icj-cij\.org)?/?case/(\d+)/?$")


@dataclass
class Zaak:
    nummer: str
    naam: str


@dataclass
class Arrest:
    nummer: str  # zaaknummer
    datum: date
    deel: str  # XX uit -jud-XX-00-en.pdf
    url: str

    @property
    def bron_id(self) -> str:
        return f"ICJ-{self.nummer}-{self.datum:%Y%m%d}-{self.deel}"


class _Lijst(HTMLParser):
    """De links `case/<n>` met hun linktekst (zaaknaam)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._actief: tuple[str, list[str]] | None = None
        self.zaken: list[Zaak] = []
        self._gezien: set[str] = set()

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag != "a" or self._actief is not None:
            return
        href = dict(attrs).get("href") or ""
        if m := _CASE_LINK.match(href):
            self._actief = (m.group(1), [])

    def handle_data(self, data: str) -> None:
        if self._actief is not None:
            self._actief[1].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._actief is not None:
            nummer, delen = self._actief
            self._actief = None
            naam = re.sub(r"\s+", " ", unescape("".join(delen))).strip()
            if nummer not in self._gezien and naam:
                self._gezien.add(nummer)
                self.zaken.append(Zaak(nummer, naam))


def lees_lijst(html: bytes | str) -> list[Zaak]:
    """Zaken uit list-of-all-cases: nummer en zaaknaam, in volgorde van de pagina."""
    p = _Lijst()
    p.feed(html.decode("utf-8", "replace") if isinstance(html, bytes) else html)
    p.close()
    return p.zaken


def lees_arresten(html: bytes | str) -> list[Arrest]:
    """De arresten op een /judgments-pagina: alleen `…-jud-XX-00-en.pdf`, datum uit de bestandsnaam."""
    tekst = html.decode("utf-8", "replace") if isinstance(html, bytes) else html
    uit, gezien = [], set()
    for m in _PDF.finditer(tekst):
        zaak_url, nummer, dag, deel = m.groups()
        if zaak_url != nummer:
            continue
        url = m.group(0)
        if url in gezien:
            continue
        try:
            datum = datetime.strptime(dag, "%Y%m%d").date()
        except ValueError:
            continue
        gezien.add(url)
        uit.append(Arrest(nummer, datum, deel, url))
    return uit


def citatie(naam: str, datum: date) -> str:
    """'Application of … (The Gambia v. Myanmar), IGH 22 juli 2022'."""
    return f"{naam}, IGH {datum.day} {_MAANDEN[datum.month - 1]} {datum.year}"


def bewaar(db: Session, zaak: Zaak, a: Arrest) -> Uitspraak:
    u = (db.scalar(select(Uitspraak).where(Uitspraak.bron_id == a.bron_id))
         or Uitspraak(bron_id=a.bron_id, stelsel_code="UN"))
    u.gerecht_code = "UN-IGH"
    u.citatie = citatie(zaak.naam, a.datum)
    u.titel = zaak.naam
    u.zaaknummer = zaak.nummer
    u.datum = a.datum
    u.taal = "en"
    u.bron_url = a.url
    u.tekst = None
    u.samenvatting = None
    u.opgehaald = now()
    db.add(u)
    db.flush()
    return u


@dataclass
class Resultaat:
    totaal_bron: int | None = None
    bekeken: int = 0
    nieuw: int = 0
    overgeslagen: int = 0
    fouten: int = 0


def importeer(db: Session, limiet: int | None = None, opnieuw: bool = False,
              melding: Callable[[str], None] = print, c=None) -> Resultaat:
    gerechten.zorg(db)
    res = Resultaat()
    eigen = c is None
    c = c or http.client()
    try:
        r = c.get(LIJST)
        r.raise_for_status()
        zaken = lees_lijst(r.content)
        res.totaal_bron = len(zaken)
        if limiet is not None:
            zaken = zaken[:limiet]
        bestaand = set(db.scalars(select(Uitspraak.bron_id).where(Uitspraak.stelsel_code == "UN")))
        for zaak in zaken:
            try:
                r = c.get(ARRESTEN.format(n=zaak.nummer))
                r.raise_for_status()
                arresten = lees_arresten(r.content)
            except Exception as e:  # noqa: BLE001 — één kapotte zaak mag de rest niet tegenhouden
                res.fouten += 1
                melding(f"  {zaak.nummer} ({zaak.naam}): {e}")
                continue
            for a in arresten:
                res.bekeken += 1
                if a.bron_id in bestaand and not opnieuw:
                    res.overgeslagen += 1
                    continue
                try:
                    bewaar(db, zaak, a)
                    bestaand.add(a.bron_id)
                    res.nieuw += 1
                except Exception as e:  # noqa: BLE001
                    db.rollback()
                    res.fouten += 1
                    melding(f"  {a.bron_id}: {e}")
                    continue
                if res.nieuw % 50 == 0:
                    db.commit()
                    melding(f"  {res.bekeken} bekeken, {res.nieuw} nieuw")
        db.commit()
    finally:
        if eigen:
            c.close()
    return res
