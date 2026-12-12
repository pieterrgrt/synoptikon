"""Uitspraken als eigen gegevens: verwijzingen herkennen en opslaan, het citatienetwerk opbouwen en opvragen.

Een uitspraak verwijst naar andere uitspraken (ECLI, Britse neutrale citatie, Amerikaanse reporter-citatie, zaaknummer
van het Hof van Justitie) en naar wetsartikelen (via `citaties.refs`). Elke verwijzing wordt een `Verwijzing`; wijst ze
naar een uitspraak die al in de database staat, dan komt die id erbij (`koppel`), anders alleen de citatie, die later
alsnog wordt gekoppeld als de uitspraak binnenkomt.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..models import Gerecht, Uitspraak, Verwijzing
from . import citaties

ECLI = re.compile(r"\bECLI:[A-Z]{2}:[A-Z0-9]{1,7}:\d{4}:[A-Z0-9.]{1,25}", re.I)
# [2020] UKSC 1 · [2019] EWCA Civ 123 · [2018] EWHC 456 (Ch)
UK_NEUTRAAL = re.compile(r"\[(\d{4})\]\s+(UKSC|UKPC|UKHL|EWCA\s+(?:Civ|Crim)|EWHC)\s+(\d+)(?:\s+\((?:Ch|QB|KB|Comm|Fam|Admin|TCC|Pat|IPEC)\))?")
# 347 U.S. 483 · 123 F.3d 456 · 12 F. Supp. 2d 34 · 141 S. Ct. 1
US_REPORTER = re.compile(r"\b(\d{1,4})\s+(U\.S\.|S\.\s?Ct\.|F\.\s?(?:2d|3d|4th)|F\.\s?Supp\.(?:\s?[23]d)?)\s+(\d{1,5})\b")
# C-26/62 · T-201/04 (HvJ/Gerecht, zonder ECLI)
HVJ_ZAAK = re.compile(r"\b(?:zaak|case|affaire|Rs\.|Rechtssache)\s+([CT])-(\d{1,4})/(\d{2})\b", re.I)


def _schoon(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def uitspraak_citaties(tekst: str) -> list[str]:
    """Alle citaties van uitspraken in een tekst, genormaliseerd en zonder dubbelen, in volgorde van voorkomen."""
    gevonden: list[tuple[int, str]] = []
    for m in ECLI.finditer(tekst):
        gevonden.append((m.start(), m.group(0).upper().rstrip(".")))
    for m in UK_NEUTRAAL.finditer(tekst):
        gevonden.append((m.start(), _schoon(m.group(0))))
    for m in US_REPORTER.finditer(tekst):
        gevonden.append((m.start(), _schoon(m.group(0))))
    for m in HVJ_ZAAK.finditer(tekst):
        gevonden.append((m.start(), f"{m.group(1).upper()}-{m.group(2)}/{m.group(3)}"))
    uit, gezien = [], set()
    for _, c in sorted(gevonden):
        if c not in gezien:
            gezien.add(c)
            uit.append(c)
    return uit


def verwijzingen_van(tekst: str, stelsel: str, eigen: str | None = None) -> list[Verwijzing]:
    """Verwijzingen (nog zonder van_id) uit een tekst: eerst uitspraken, dan wetsartikelen. `eigen` = de eigen
    citatie/ECLI, die wordt overgeslagen."""
    uit = [Verwijzing(soort="uitspraak", naar_citatie=c) for c in uitspraak_citaties(tekst) if c != (eigen or "").upper()]
    for r in citaties.refs(tekst, stelsel):
        if r.nummer:
            uit.append(Verwijzing(soort="wet", naar_stelsel=r.stelsel, naar_wet=r.wet, naar_nummer=r.nummer))
    return uit


def bewaar_verwijzingen(db: Session, u: Uitspraak, verwijzingen: list[Verwijzing]) -> None:
    """Vervangt de verwijzingen van `u` en koppelt ze aan uitspraken die er al zijn."""
    db.query(Verwijzing).filter(Verwijzing.van_id == u.id).delete()
    ids = dict(db.execute(select(Uitspraak.bron_id, Uitspraak.id).where(
        Uitspraak.bron_id.in_([v.naar_citatie for v in verwijzingen if v.naar_citatie]))).all())
    for v in verwijzingen:
        v.van_id = u.id
        if v.naar_citatie:
            v.naar_uitspraak_id = ids.get(v.naar_citatie)
        db.add(v)


def koppel(db: Session, u: Uitspraak) -> int:
    """Bestaande verwijzingen naar de citatie van `u` krijgen alsnog zijn id (als u na de citerende uitspraak kwam)."""
    r = db.execute(update(Verwijzing).where(Verwijzing.naar_citatie == u.bron_id, Verwijzing.naar_uitspraak_id.is_(None))
                   .values(naar_uitspraak_id=u.id))
    return r.rowcount or 0


@dataclass
class Netwerk:
    verwijst_naar: list[tuple[str, Uitspraak | None]]  # (citatie, uitspraak als die er is)
    geciteerd_door: list[Uitspraak]
    wetten: list[Verwijzing]


def netwerk(db: Session, u: Uitspraak, maximum: int = 200) -> Netwerk:
    vw = list(db.scalars(select(Verwijzing).where(Verwijzing.van_id == u.id).order_by(Verwijzing.id)))
    doel_ids = [v.naar_uitspraak_id for v in vw if v.naar_uitspraak_id]
    doelen = {x.id: x for x in db.scalars(select(Uitspraak).where(Uitspraak.id.in_(doel_ids)))} if doel_ids else {}
    naar = [(v.naar_citatie, doelen.get(v.naar_uitspraak_id)) for v in vw if v.soort == "uitspraak"]
    door = list(db.scalars(select(Uitspraak).join(Verwijzing, Verwijzing.van_id == Uitspraak.id)
                           .where(Verwijzing.naar_uitspraak_id == u.id).distinct()
                           .order_by(Uitspraak.datum.desc()).limit(maximum)))
    return Netwerk(naar, door, [v for v in vw if v.soort == "wet"])


def bij_artikel(db: Session, stelsel: str, nummer: str, wet: str | None = None, maximum: int = 20) -> list[Uitspraak]:
    """Uitspraken die een artikel noemen, nieuwste eerst."""
    q = select(Uitspraak).join(Verwijzing, Verwijzing.van_id == Uitspraak.id).where(
        Verwijzing.soort == "wet", Verwijzing.naar_stelsel == stelsel, Verwijzing.naar_nummer == nummer)
    q = q.where(Verwijzing.naar_wet == wet) if wet else q.where(Verwijzing.naar_wet.is_(None))
    return list(db.scalars(q.distinct().order_by(Uitspraak.datum.desc()).limit(maximum)))


def meest_geciteerd(db: Session, stelsel: str | None = None, maximum: int = 20) -> list[tuple[Uitspraak, int]]:
    """De uitspraken die binnen de database het vaakst worden geciteerd (kandidaat-leading cases)."""
    n = func.count(Verwijzing.id).label("n")
    q = select(Uitspraak, n).join(Verwijzing, Verwijzing.naar_uitspraak_id == Uitspraak.id)
    if stelsel:
        q = q.where(Uitspraak.stelsel_code == stelsel)
    return [(u, k) for u, k in db.execute(q.group_by(Uitspraak.id).order_by(n.desc()).limit(maximum)).all()]


def lijst(db: Session, stelsel: str | None = None, gerecht: str | None = None, q: str = "", pagina: int = 1,
          per: int = 50) -> tuple[list[Uitspraak], int]:
    s = select(Uitspraak)
    if stelsel:
        s = s.where(Uitspraak.stelsel_code == stelsel)
    if gerecht:
        s = s.where(Uitspraak.gerecht_code == gerecht)
    if q:
        term = f"%{q}%"
        s = s.where((Uitspraak.bron_id.ilike(term)) | (Uitspraak.titel.ilike(term)) | (Uitspraak.samenvatting.ilike(term))
                    | (Uitspraak.zaaknummer.ilike(term)))
    totaal = db.scalar(select(func.count()).select_from(s.subquery())) or 0
    rijen = list(db.scalars(s.order_by(Uitspraak.datum.desc(), Uitspraak.id.desc()).offset((pagina - 1) * per).limit(per)))
    return rijen, totaal


def gerechten_per_stelsel(db: Session) -> dict[str, list[tuple[Gerecht, int]]]:
    n = dict(db.execute(select(Uitspraak.gerecht_code, func.count()).group_by(Uitspraak.gerecht_code)).all())
    uit: dict[str, list[tuple[Gerecht, int]]] = {}
    for g in db.scalars(select(Gerecht).order_by(Gerecht.stelsel_code, Gerecht.niveau, Gerecht.code)):
        uit.setdefault(g.stelsel_code, []).append((g, n.get(g.code, 0)))
    return uit
