"""Leading cases uit `seed/leading_cases.py` als `Uitspraak`: alleen metadata en een eigen samenvatting, nooit de tekst.

Een lid van een thema (`seed/correspondenties.py`) en een blad in de systematiek verwijzen ernaar met
`zaak:<citatie>`; dat mag de `bron_id` zijn of een parallelle vindplaats. Leest een importer dezelfde uitspraak later
met tekst in, dan vult hij deze rij aan (zelfde `bron_id`).
"""
from __future__ import annotations

import json
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from ..models import Correspondentie, Systematiek, Uitspraak, now
from . import gerechten, uitspraken

PREFIX = "zaak:"
COMMON_LAW = ("EN", "US")
EERSTE_KEER = "US-LEER"  # knoop die er pas is als de zaken één keer in de thema's zijn gezet


def vind(db: Session, stelsel: str, citatie: str) -> Uitspraak | None:
    """De uitspraak met deze citatie, als `bron_id` of als parallelle vindplaats."""
    doel = uitspraken.normaliseer(citatie)
    u = db.scalar(select(Uitspraak).where(Uitspraak.stelsel_code == stelsel, Uitspraak.bron_id == doel))
    if u is not None:
        return u
    kandidaten = db.scalars(select(Uitspraak).where(
        Uitspraak.stelsel_code == stelsel, Uitspraak.parallel.contains(json.dumps(doel, ensure_ascii=False)[1:-1], autoescape=True)))
    return next((u for u in kandidaten if doel in uitspraken.sleutels(u)), None)


def citatie(z: dict) -> str:
    """'Donoghue v Stevenson [1932] AC 562' · 'Palsgraf v. Long Island Railroad Co., 248 N.Y. 339 (1928)'."""
    if z["stelsel"] == "US":
        return f"{z['titel']}, {z['bron_id']} ({' '.join(filter(None, (z.get('hof'), z['datum'][:4])))})"
    return f"{z['titel']} {z['bron_id']}"


def is_eigen_samenvatting(u: Uitspraak) -> bool:
    """Of de samenvatting die van de seed is, en niet de inhoudsindicatie van de bron."""
    from ..seed.leading_cases import LEADING_CASES

    return bool(u.samenvatting) and any(z["samenvatting"] == u.samenvatting for z in LEADING_CASES)


def zorg(db: Session) -> list[Uitspraak]:
    """Zet de zaken uit de seed die er nog niet zijn erbij; geeft de nieuwe. Een bestaande rij krijgt alleen wat leeg is,
    en zolang er geen ingelezen tekst is volgt ze de seed (citatie, samenvatting en bron kunnen daar verbeterd zijn)."""
    from ..seed.leading_cases import LEADING_CASES

    gerechten.zorg(db)
    nieuw = []
    for z in LEADING_CASES:
        waarden = dict(
            gerecht_code=z["gerecht"], citatie=citatie(z), titel=z["titel"], samenvatting=z["samenvatting"], bron_url=z["bron_url"],
            parallel=json.dumps(z["parallel"], ensure_ascii=False) if z.get("parallel") else None,
            datum=date.fromisoformat(z["datum"]) if len(z["datum"]) == 10 else None,  # van oude zaken is soms alleen het jaar bekend
        )
        u = vind(db, z["stelsel"], z["bron_id"])
        if u is None:
            # Webapp en nachttaak kunnen tegelijk starten: wie tweede is, slaat de rij over.
            r = db.execute(insert(Uitspraak).values(
                stelsel_code=z["stelsel"], bron_id=z["bron_id"], taal="en", opgehaald=now(), **waarden).on_conflict_do_nothing())
            u = vind(db, z["stelsel"], z["bron_id"])
            if r.rowcount and u is not None:
                uitspraken.koppel(db, u)
                nieuw.append(u)
            continue
        for veld, waarde in waarden.items():
            if waarde and getattr(u, veld) != waarde and (u.tekst is None or getattr(u, veld) is None):
                setattr(u, veld, waarde)
    db.flush()
    return nieuw


def bij_start(db: Session) -> None:
    """Bij elke start: nieuwe zaken met hun thema's en leerstukken erbij, zonder terug te zetten wat een beheerder uit een
    thema haalde. De eerste keer krijgt een thema zonder enig lid voor EN of US ze allemaal, ook de wetsartikelen; daarna
    komen er alleen zaken bij die voor het eerst binnenkomen. Of het de eerste keer is, blijkt uit de tak *Leerstukken*:
    die wordt hier aan het eind aangelegd. Een lege database (nog geen thema's) wacht op `synoptikon seed`."""
    from .. import seed

    if db.scalar(select(Correspondentie.id).limit(1)) is None:
        return
    eerste = db.scalar(select(Systematiek.id).where(Systematiek.code == EERSTE_KEER)) is None
    nieuw = {u.id for u in zorg(db)}
    for c, leden in seed.thema_s_met_leden(db):
        for stelsel in COMMON_LAW:
            leeg = eerste and not c.voor(stelsel)
            c.artikelen.extend(a for a in leden if a.stelsel_code == stelsel and (leeg or a.uitspraak_id in nieuw))
    seed.leerstukken(db)
    db.flush()
