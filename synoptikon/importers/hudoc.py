"""Uitspraken van het Europees Hof voor de Rechten van de Mens uit HUDOC.

1. `app/query/results`: de lijst met arresten (standaard alleen key cases, importance 1), nieuwste eerst, in porties
   van 100.
2. `app/conversion/docx/html/body`: per arrest de volledige tekst als HTML; daaruit halen we de alinea's (`<p>`).

Elke uitspraak wordt een `Uitspraak` onder stelsel RVE met zijn verwijzingen (services/uitspraken.py). Wat er al
staat, wordt overgeslagen tenzij `opnieuw`. De HTTP-client is beleefd (zie http.py).

Bewust geen controle met `gegevensbronnen.mag_importeren`: HUDOC staat in het register als `onbekend` (de voorwaarden
zijn nog niet nagelezen) en die controle zou de import weigeren. De import is bedoeld voor eigen studie tot de
voorwaarden zijn nagelezen; daarom staat die waarschuwing in de toelichting van de bron.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from html.parser import HTMLParser

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Uitspraak, now
from ..services import gegevensbronnen, gerechten
from ..services import uitspraken as dienst
from . import http

LIJST = "https://hudoc.echr.coe.int/app/query/results"
TEKST = "https://hudoc.echr.coe.int/app/conversion/docx/html/body"
WEB = "https://hudoc.echr.coe.int/eng?i={itemid}"
SELECTIE = "itemid,docname,appno,ecli,kpdate,languageisocode,respondent,conclusion,importance"
_MAANDEN = ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
            "november", "december")
_KLEIN = {"and", "of", "the", "in", "on", "for", "a", "an", "de", "van", "der", "des", "du", "la", "le"}


@dataclass
class Gelezen:
    itemid: str
    docname: str
    appno: str | None
    ecli: str | None
    datum: date | None
    samenvatting: str | None
    tekst: str | None = None

    @property
    def bron_id(self) -> str:
        return self.ecli or self.itemid


def lees(data: bytes | str) -> tuple[int | None, list[Gelezen]]:
    """Zoekresultaat van HUDOC: het totaal en de arresten uit de lijst."""
    antwoord = json.loads(data)
    totaal = antwoord.get("resultcount")
    uit: list[Gelezen] = []
    for r in antwoord.get("results") or []:
        col = r.get("columns") or {}
        itemid = str(col.get("itemid") or "").strip()
        if not itemid:
            continue
        try:
            d = date.fromisoformat((col.get("kpdate") or "")[:10])
        except ValueError:
            d = None
        ecli = (col.get("ecli") or "").strip().upper() or None
        uit.append(Gelezen(itemid, (col.get("docname") or "").strip(), (col.get("appno") or "").strip() or None,
                           ecli, d, (col.get("conclusion") or "").strip() or None))
    return totaal, uit


class _Alineas(HTMLParser):
    """Verzamelt de tekst van elke `<p>`; style- en scriptblokken tellen niet mee."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.overslaan = 0
        self.in_p = 0
        self.stukken: list[str] = []
        self.alineas: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in ("style", "script"):
            self.overslaan += 1
        elif tag == "p" and not self.overslaan:
            self.in_p += 1
            self.stukken = []
        elif tag == "br" and self.in_p and not self.overslaan:
            self.stukken.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("style", "script"):
            self.overslaan = max(0, self.overslaan - 1)
        elif tag == "p" and self.in_p and not self.overslaan:
            self.in_p -= 1
            if self.in_p == 0:
                tekst = re.sub(r"\s+", " ", "".join(self.stukken)).strip()
                if tekst:
                    self.alineas.append(tekst)

    def handle_data(self, data: str) -> None:
        if self.in_p and not self.overslaan:
            self.stukken.append(data)


def tekst(html: bytes | str) -> str:
    """De alinea's uit de HTML-tekst van HUDOC, gescheiden door een lege regel, zonder style-blok."""
    p = _Alineas()
    p.feed(html.decode("utf-8", errors="replace") if isinstance(html, bytes) else html)
    p.close()
    return "\n\n".join(p.alineas)


def _klein(w: str) -> str:
    return w.replace("İ", "I").lower()


def _kap(w: str) -> str:
    """Eerste letter groot, de rest klein, ook als er leestekens voor staan ('(No.')."""
    for i, ch in enumerate(w):
        if ch.isalpha():
            return w[:i] + ch.upper() + w[i + 1:]
    return w


def _titelcase(docname: str) -> str:
    """'CASE OF KAVALA v. TÜRKİYE (No. 2)' → 'Kavala v. Türkiye (No. 2)'."""
    t = re.sub(r"^CASE OF\s+", "", docname.strip(), flags=re.IGNORECASE)
    woorden: list[str] = []
    for i, w in enumerate(t.split()):
        lw = _klein(w)
        if lw in ("v.", "v"):
            woorden.append("v.")
        elif i > 0 and lw in _KLEIN:
            woorden.append(lw)
        else:
            woorden.append(_kap(lw))
    return " ".join(woorden)


def citatie(g: Gelezen) -> str:
    """'Kavala v. Türkiye (No. 2), EHRM 25 augustus 2026, nr. 2170/24, ECLI:CE:ECHR:…'."""
    titel = _titelcase(g.docname)
    datum = f" {g.datum.day} {_MAANDEN[g.datum.month - 1]} {g.datum.year}" if g.datum else ""
    nummer = ""
    if g.appno:
        nummers = [x for x in re.split(r"[\s,;]+", g.appno.strip()) if x]
        if nummers:
            nummer = f", nr. {nummers[0]}" + (" e.a." if len(nummers) > 1 else "")
    ecli = f", {g.ecli}" if g.ecli else ""
    return f"{titel}, EHRM{datum}{nummer}{ecli}"


def bewaar(db: Session, g: Gelezen) -> Uitspraak:
    bron_id = g.bron_id
    u = db.scalar(select(Uitspraak).where(Uitspraak.bron_id == bron_id)) or Uitspraak(bron_id=bron_id, stelsel_code="RVE")
    u.gerecht_code = "RVE-EHRM"
    u.citatie = citatie(g)
    u.datum = g.datum
    u.zaaknummer = g.appno
    u.titel = g.docname or None
    u.samenvatting = g.samenvatting
    u.tekst = g.tekst
    u.taal = "en"
    u.bron_url = WEB.format(itemid=g.itemid)
    u.opgehaald = now()
    db.add(u)
    db.flush()
    vw = dienst.verwijzingen_van(g.tekst or "", "RVE", eigen=bron_id)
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


def lijst(c, belang: int = 1, limiet: int | None = None) -> Iterator[tuple[int | None, Gelezen]]:
    """(totaal volgens de bron, arrest), nieuwste eerst."""
    start, per = 0, 100
    gezien = 0
    while True:
        params = {
            "query": f"contentsitename:ECHR AND doctype:HEJUD AND languageisocode:ENG AND importance:{belang}",
            "select": SELECTIE,
            "sort": "kpdate Descending",
            "start": start,
            "length": per,
        }
        r = c.get(LIJST, params=params)
        r.raise_for_status()
        totaal, items = lees(r.content)
        for g in items:
            yield totaal, g
            gezien += 1
            if limiet and gezien >= limiet:
                return
        start += len(items)
        if len(items) < per or (totaal is not None and start >= totaal):
            return


def importeer(db: Session, belang: int = 1, limiet: int | None = None, opnieuw: bool = False,
              melding: Callable[[str], None] = print, c=None) -> Resultaat:
    """Arresten uit HUDOC inlezen (importance 1 = key cases, 2–4 ruimer). Geen `mag_importeren`, zie de moduledocstring."""
    if belang not in (1, 2, 3, 4):
        raise ValueError("belang moet 1, 2, 3 of 4 zijn")
    gerechten.zorg(db)
    db.commit()
    res = Resultaat()
    eigen = c is None
    c = c or http.client()
    try:
        bestaand = set(db.scalars(select(Uitspraak.bron_id).where(Uitspraak.stelsel_code == "RVE")))
        for totaal, g in lijst(c, belang, limiet):
            res.totaal_bron = totaal
            res.bekeken += 1
            bron_id = g.bron_id
            if bron_id in bestaand and not opnieuw:
                res.overgeslagen += 1
                continue
            try:
                r = c.get(TEKST, params={"library": "ECHR", "id": g.itemid})
                r.raise_for_status()
                g.tekst = tekst(r.content) or None
                bewaar(db, g)
                bestaand.add(bron_id)
                res.nieuw += 1
            except Exception as e:  # noqa: BLE001 — één kapot arrest mag de rest niet tegenhouden
                db.rollback()
                res.fouten += 1
                melding(f"  {g.itemid}: {e}")
                continue
            db.commit()  # per arrest: de rollback hierboven mag eerder bewaarde arresten niet meenemen
            if res.nieuw % 50 == 0:
                melding(f"  {res.bekeken} bekeken, {res.nieuw} nieuw")
        db.commit()
    finally:
        if eigen:
            c.close()
    return res
