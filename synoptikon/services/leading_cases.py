"""Leading cases uit `seed/leading_cases.py` als `Uitspraak`: alleen metadata en een eigen samenvatting, nooit de tekst.

Een lid van een thema (`seed/correspondenties.py`) en een blad in de systematiek verwijzen ernaar met
`zaak:<citatie>`; dat mag de `bron_id` zijn of een parallelle vindplaats. Leest een importer dezelfde uitspraak later
met tekst in, dan vult hij deze rij aan (zelfde `bron_id`).
"""
from __future__ import annotations

import json
import re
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


def partij(naam: str | None) -> str:
    """Het eerste woord van de laatste partij, om dezelfde zaak te herkennen bij een andere schrijfwijze van de naam:
    'Nationwide Mut. Ins. Co. v. Darden' · 'Nationwide Mutual Insurance Co. v. Darden' → 'darden'."""
    laatste = re.split(r"\s+v\.?\s+", naam or "", flags=re.I)[-1]
    return next(iter(re.findall(r"\w+", laatste.casefold())), "")


_COURTLISTENER = re.compile(r"https://www\.courtlistener\.com/opinion/(\d+)/")


def _andere_zaak(z: dict, u: Uitspraak) -> bool:
    """Of `u` op de vindplaats van `z` een andere zaak uit CourtListener is (op één bladzijde kunnen er meer staan). Een
    ingelezen zaak van dezelfde dag is dezelfde: alleen haar naam is dan anders geschreven."""
    if not _COURTLISTENER.match(u.bron_url or "") or partij(u.titel) == partij(z["titel"]):
        return False
    return u.tekst is None or u.datum is None or u.datum.isoformat() != z["datum"]


def _maak_plaats(db: Session, z: dict, bezetter: Uitspraak, eigen: Uitspraak | None) -> None:
    """Op de vindplaats van `z` staat een andere zaak: die krijgt haar CourtListener-nummer als id, zoals de importer ook
    doet, en houdt de vindplaats als parallelle. Stond `z` er zelf al onder haar nummer (`eigen`), dan schuift zij door."""
    m = _COURTLISTENER.match(bezetter.bron_url or "")
    bezetter.bron_id = f"CourtListener {m.group(1)}"
    bezetter.parallel = json.dumps([z["bron_id"], *(p for p in uitspraken.parallellen(bezetter) if p != z["bron_id"])])
    db.flush()
    if eigen is not None:
        ook = [p for p in uitspraken.parallellen(eigen) if p != z["bron_id"]]
        eigen.bron_id, eigen.parallel = z["bron_id"], json.dumps(ook) if ook else None
        db.flush()


def _via_parallel(db: Session, zaken: list[dict]) -> dict[tuple[str, str], int]:
    """(stelsel, bron_id) → uitspraak die deze zaak als parallelle vindplaats heeft, en niet een andere zaak op dezelfde
    bladzijde is. In één keer voor alle zaken: die kolom heeft geen index, en van de VS kunnen er honderdduizenden
    uitspraken staan. Normaliseren is het duurst, dus alleen als het laatste deel (de bladzijde) klopt; dat blijft daarbij
    gelijk."""
    gezocht = {(z["stelsel"], uitspraken.normaliseer(z["bron_id"])): z for z in zaken}
    eind = {c.rsplit(" ", 1)[-1] for _, c in gezocht}
    gevonden: list[tuple[tuple[str, str], int]] = []
    if gezocht:
        for uid, stelsel, parallel in db.execute(select(Uitspraak.id, Uitspraak.stelsel_code, Uitspraak.parallel).where(
                Uitspraak.stelsel_code.in_({s for s, _ in gezocht}), Uitspraak.parallel.is_not(None)).execution_options(yield_per=10_000)):
            if not any(e in eind for e in re.findall(r'([^\s"]+)\s*"', parallel)):
                continue
            gevonden += [((stelsel, c), uid) for c in uitspraken.lees_parallel(parallel) if (stelsel, c) in gezocht]
    uit: dict[tuple[str, str], int] = {}
    for sleutel, uid in gevonden:
        if sleutel not in uit and not _andere_zaak(gezocht[sleutel], db.get(Uitspraak, uid)):
            uit[sleutel] = uid
    return uit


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
    """Zet de zaken uit de seed die er nog niet zijn erbij; geeft de nieuwe. Een bestaande rij volgt de
    seed zolang er geen ingelezen tekst is; daarna krijgt ze alleen wat leeg is, en altijd de eigen samenvatting: die toont het
    thema, niet de inhoudsindicatie van de bron."""
    from ..seed.leading_cases import LEADING_CASES

    gerechten.zorg(db)
    nieuw = []
    # Niet ook op stelsel filteren: dan kiest SQLite die index en leest hij bij elke start alle uitspraken van de VS.
    op_id = {(u.stelsel_code, u.bron_id): u for u in db.scalars(
        select(Uitspraak).where(Uitspraak.bron_id.in_([z["bron_id"] for z in LEADING_CASES])))}
    bezet = {k: op_id.pop(k) for z in LEADING_CASES if (k := (z["stelsel"], z["bron_id"])) in op_id and _andere_zaak(z, op_id[k])}
    parallel = _via_parallel(db, [z for z in LEADING_CASES if (z["stelsel"], z["bron_id"]) not in op_id])
    for z in LEADING_CASES:
        waarden = dict(
            gerecht_code=z["gerecht"], citatie=citatie(z), titel=z["titel"], samenvatting=z["samenvatting"], bron_url=z["bron_url"],
            parallel=json.dumps(z["parallel"], ensure_ascii=False) if z.get("parallel") else None,
            datum=date.fromisoformat(z["datum"]) if len(z["datum"]) == 10 else None,  # van oude zaken is soms alleen het jaar bekend
        )
        sleutel = (z["stelsel"], z["bron_id"])
        u = op_id.get(sleutel) or (db.get(Uitspraak, parallel[sleutel]) if sleutel in parallel else None)
        if sleutel in bezet:
            _maak_plaats(db, z, bezet[sleutel], u)
        if u is None:
            # Webapp en nachttaak kunnen tegelijk starten: wie tweede is, slaat de rij over.
            r = db.execute(insert(Uitspraak).values(
                stelsel_code=z["stelsel"], bron_id=z["bron_id"], taal="en", opgehaald=now(), **waarden).on_conflict_do_nothing())
            u = vind(db, z["stelsel"], z["bron_id"])
            if r.rowcount and u is not None:
                uitspraken.koppel(db, u)
                nieuw.append(u)
            continue
        if u.tekst is None:
            u.bron_id = z["bron_id"]  # gevonden via een parallelle vindplaats: anders is de zaak straks niet terug te vinden
        for veld, waarde in waarden.items():
            if waarde and getattr(u, veld) != waarde and (u.tekst is None or getattr(u, veld) is None or veld == "samenvatting"):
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
