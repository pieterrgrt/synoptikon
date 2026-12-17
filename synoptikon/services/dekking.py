"""Dekking: hoe compleet is elk stelsel? De noemer is wat het officiële register als geldend noemt, de teller wat
daarvan in Synoptikon staat. Zo betekent 'compleet' iets meetbaars.

Per stelsel één methode:

* `register` — er is een officiële lijst om tegen te meten:
  - DE: de inhoudsopgave van gesetze-im-internet.de (alle bundeswetten en -verordeningen);
  - NL: de BWB-lijst van geldende wetten, rijkswetten, AMvB's en rijks-AMvB's (`bwb.SOORTEN`);
  - EU: de catalogus van geldende handelingen uit Cellar (tabel `eu_handeling`, bijgehouden door `bijwerken`);
  - FR: de codes uit de LEGI-dump, als die er is.
* `selectie` — er is (nog) geen importer die het hele register kan lezen; de noemer is dan alleen onze eigen keuze
  uit `register.WETTEN`. Dat percentage zegt niets over het stelsel zelf en wordt ook zo getoond.

`synoptikon dekking` meet en schrijft één rij per stelsel in `dekking`; de pagina /dekking toont ze."""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Dekking, EuHandeling, Stelsel, Wettekst, ZonderTekst, now

_MAX_ONTBREKEND = 200


@dataclass
class Meting:
    methode: str
    bron: str
    officieel: set[str]


def _aanwezig(db: Session, stelsel: str) -> set[str]:
    return {w for (w,) in db.execute(select(Wettekst.wet_id).where(Wettekst.stelsel_code == stelsel)) if w}


def _zonder_tekst(db: Session, stelsel: str) -> set[str]:
    """Wat in het register staat maar waarvan de bron geen tekst geeft (tabel `zonder_tekst`)."""
    return set(db.scalars(select(ZonderTekst.wet_id).where(ZonderTekst.stelsel_code == stelsel))) - _aanwezig(db, stelsel)


def _de(db: Session) -> Meting:
    from ..importers import gii

    lijst = {kurz.lower() for _, kurz in gii.toc()}
    # Waarvan de bron alleen de titel geeft, valt niets op te halen; hoeveel dat er zijn, staat erbij.
    leeg = lijst & _zonder_tekst(db, "DE")
    bron = "gesetze-im-internet.de: alle Gesetze und Verordnungen des Bundes"
    return Meting("register", f"{bron} ({len(leeg)} met alleen een titel tellen niet mee)" if leeg else bron, lijst - leeg)


def _nl(db: Session) -> Meting:
    from ..importers import bwb

    return Meting("register", "BWB: geldende wetten, rijkswetten, AMvB's en rijks-AMvB's",
                  {r.id for r in bwb.geldende()})


def _eu(db: Session) -> Meting:
    lijst = {c for (c,) in db.execute(select(EuHandeling.celex))}
    leeg = _zonder_tekst(db, "EU") & lijst
    bron = "Cellar: geldende handelingen (verordeningen, richtlijnen, kaderbesluiten)"
    return Meting("register", f"{bron} ({len(leeg)} die er alleen als scan zijn, tellen niet mee)" if leeg else bron, lijst - leeg)


def _fr(db: Session) -> Meting | None:
    from ..importers import legi, legi_dump

    if not legi_dump.alle(settings.legi_dir):
        return None
    return Meting("register", "Légifrance (LEGI): codes en vigueur", {code for code, _ in legi.codes(settings.legi_dir)})


REGISTERS: dict[str, Callable[[Session], Meting | None]] = {"DE": _de, "NL": _nl, "EU": _eu, "FR": _fr}


def _selectie(stelsel: str) -> Meting:
    from ..importers import register
    from ..importers.bijwerken import _wet_id

    return Meting("selectie", "eigen selectie (register.py); geen officiële lijst",
                  {_wet_id(w) for w in register.WETTEN if w.stelsel == stelsel})


def meet(db: Session, stelsel: str) -> Dekking:
    """Meet één stelsel en schrijft de rij; een fout bij het ophalen van de lijst komt in `fout`, de oude cijfers blijven."""
    rij = db.get(Dekking, stelsel) or Dekking(stelsel_code=stelsel, methode="selectie", totaal=0, aanwezig=0)
    db.add(rij)
    try:
        m = (REGISTERS[stelsel](db) if stelsel in REGISTERS else None) or _selectie(stelsel)
    except Exception as e:  # netwerk of bron weg: niet de hele meting laten vallen
        rij.fout, rij.gemeten = f"{type(e).__name__}: {e}"[:500], now()
        return rij
    al = _aanwezig(db, stelsel)
    # EU-teksten in andere talen dragen een achtervoegsel (32016R0679.fr); die tellen voor de handeling zelf.
    if stelsel == "EU":
        al = {w.split(".")[0] for w in al}
    mist = sorted(m.officieel - al)
    rij.methode, rij.bron, rij.totaal = m.methode, m.bron, len(m.officieel)
    rij.aanwezig = len(m.officieel & al)
    rij.ontbrekend = json.dumps(mist[:_MAX_ONTBREKEND])
    rij.gemeten, rij.fout = now(), None
    return rij


def meet_alles(db: Session, stelsels: list[str] | None = None, melder: Callable[[str], None] = print) -> list[Dekking]:
    codes = stelsels or [c for (c,) in db.execute(select(Stelsel.code).where(Stelsel.actief.is_(True)).order_by(Stelsel.volgorde))]
    uit = []
    for code in codes:
        rij = meet(db, code)
        db.commit()
        melder(f"{code}: {rij.aanwezig}/{rij.totaal} ({rij.methode})" + (f" — fout: {rij.fout}" if rij.fout else ""))
        uit.append(rij)
    return uit


def overzicht(db: Session) -> list[Dekking]:
    """Alle metingen: eerst de officiële registers (laagste dekking eerst), dan de eigen selecties."""
    rijen = list(db.scalars(select(Dekking)))
    return sorted(rijen, key=lambda r: (r.methode != "register", r.procent if r.procent is not None else 101, r.stelsel_code))
