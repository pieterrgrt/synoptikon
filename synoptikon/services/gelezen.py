"""Laatst gelezen: de artikelen die een profiel het laatst opende, voor de startpagina.

Per profiel hooguit 20 rijen; hetzelfde artikel (stelsel, nummer, wet) opnieuw openen ververst de rij en zet hem vooraan.
"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import Gelezen
from .artikelen import Ref

MAX = 20


def _zelfde_wet(wet: str | None):
    return Gelezen.wet.is_(None) if wet is None else Gelezen.wet == wet


def onthoud(db: Session, profiel_id: int, ref: Ref, titel: str) -> None:
    """Onthoud dat dit profiel dit artikel opende; een bestaande rij verdwijnt en de oudste boven de 20 gaat weg."""
    if ref.nummer is None:
        return
    db.execute(delete(Gelezen).where(
        Gelezen.profiel_id == profiel_id,
        Gelezen.stelsel == ref.stelsel,
        Gelezen.nummer == ref.nummer,
        _zelfde_wet(ref.wet),
    ))
    db.add(Gelezen(
        profiel_id=profiel_id,
        stelsel=ref.stelsel,
        nummer=ref.nummer,
        wet=ref.wet,
        titel=titel[:200],
    ))
    db.flush()
    ids = db.scalars(
        select(Gelezen.id).where(Gelezen.profiel_id == profiel_id)
        .order_by(Gelezen.aangemaakt.asc(), Gelezen.id.asc())
    ).all()
    if len(ids) > MAX:
        db.execute(delete(Gelezen).where(Gelezen.id.in_(ids[:len(ids) - MAX])))
        db.flush()


def laatste(db: Session, profiel_id: int, n: int = 5) -> list[Gelezen]:
    """De laatste n artikelen van dit profiel, nieuwste eerst."""
    return list(db.scalars(
        select(Gelezen).where(Gelezen.profiel_id == profiel_id)
        .order_by(Gelezen.aangemaakt.desc(), Gelezen.id.desc())
        .limit(n)
    ).all())


def wis(db: Session, profiel_id: int) -> None:
    """Wis de hele lijst van dit profiel."""
    db.execute(delete(Gelezen).where(Gelezen.profiel_id == profiel_id))
    db.flush()
