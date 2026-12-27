"""Artikelen per wettekst, één keer geteld voor `stelselkeuze.aantallen` en `bibliotheek.overzicht`.

Over alle artikelen gaan kost bij een volle database tientallen seconden; twee keer is dubbel zoveel. Daarom één scan
(`per_wettekst`), met de cache van `verversen`, waar beide hun cijfers uit afleiden."""
from __future__ import annotations

import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Wettekst, WettekstArtikel
from . import verversen

_cache: dict = {}  # per verborgen.nu(): de beheerder ziet andere stelsels dan de rest


def _scan(db: Session) -> list[tuple]:
    # De stelselcode (ruim 180 verschillende waarden) komt op elke rij terug: één object per code houdt de lijst van
    # ruim 66.000 rijen klein (#489, webcontainer van 384 MB).
    return [(r[0], sys.intern(r[1]), *r[2:]) for r in db.execute(
        select(Wettekst.id, Wettekst.stelsel_code, Wettekst.wet_id, Wettekst.wet, Wettekst.titel, func.count(WettekstArtikel.id))
        .outerjoin(WettekstArtikel, WettekstArtikel.wettekst_id == Wettekst.id)
        .group_by(Wettekst.id)).all()]


def per_wettekst(db: Session, vernieuw: bool = False) -> list[tuple]:
    """`(wettekst_id, stelsel_code, wet_id, wet, titel, aantal artikelen)` per wettekst, ook zonder artikelen. Dezelfde
    lijst (hetzelfde object) tot de volgende verversing."""
    return verversen.vers(_cache, db, _scan, vernieuw)
