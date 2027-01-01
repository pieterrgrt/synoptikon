"""Artikelen per stelsel, één keer geteld voor `stelselkeuze.aantallen` en `bibliotheek.overzicht`.

Over alle artikelen gaan kost bij een volle database tientallen seconden; twee keer is dubbel zoveel. Daarom één scan,
met de cache van `verversen`, waar beide hun cijfers uit afleiden.

Bewaard wordt een samenvatting per stelsel, geen rij per wettekst: de titels van tienduizenden wetten, per variant (met
en zonder de verborgen stelsels), brachten de webcontainer van 384 MB over haar grens (#507)."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import verborgen
from ..models import Stelsel, Wettekst, WettekstArtikel
from . import verversen

# Zoveel wetten per stelsel houden hun titel; meer toont geen pagina (`bibliotheek.RUGGEN` is de grootste afnemer).
BEWAARD = 14

_cache: dict = {}   # de telling over alle stelsels, ook de verborgen
_zicht: dict = {}   # per verborgen.nu(): (die telling, de telling zonder de verborgen stelsels)


@dataclass(frozen=True, slots=True)
class Wet:
    """Eén wet: alle versies samen, met naam en titel van de oudste wettekst."""

    wettekst_id: int
    wet_id: str
    wet: str | None
    titel: str
    artikelen: int


@dataclass(frozen=True, slots=True)
class Telling:
    """Eén stelsel. Een EU-handeling telt één keer als wet; haar taalversies (`12016E.nl`) tellen alleen mee in
    `artikelen_alle`."""

    wetten_alle: int               # ook wetten zonder artikelen
    artikelen_alle: int            # met de taalversies van de EU
    wetten: int                    # wetten met artikelen
    artikelen: int                 # in die wetten
    eerste_id: int                 # de oudste wettekst met artikelen; 0 als die er niet is
    grootste: tuple[Wet, ...]      # hooguit `BEWAARD`, de grootste eerst; bij gelijke stand de oudste


def _tel(db: Session, code: str) -> Telling | None:
    per_wet: dict[str, list[int]] = {}  # wet_id -> [id van de oudste wettekst met artikelen, aantal artikelen]
    alle: set[str] = set()
    artikelen_alle = 0
    for wid, wet_id, n in db.execute(
            select(Wettekst.id, Wettekst.wet_id, func.count(WettekstArtikel.id))
            .outerjoin(WettekstArtikel, WettekstArtikel.wettekst_id == Wettekst.id)
            .where(Wettekst.stelsel_code == code, Wettekst.eigen.is_(False) | Wettekst.vrij.is_(True)).group_by(Wettekst.id).order_by(Wettekst.id)):
        artikelen_alle += n
        if code == "EU" and "." in wet_id:
            continue
        alle.add(wet_id)
        if n:
            per_wet.setdefault(wet_id, [wid, 0])[1] += n
    if not alle and not artikelen_alle:
        return None
    top = sorted(per_wet.items(), key=lambda kv: (-kv[1][1], kv[1][0]))[:BEWAARD]
    namen = {r.id: r for r in db.execute(
        select(Wettekst.id, Wettekst.wet, Wettekst.titel).where(Wettekst.id.in_([wid for _w, (wid, _n) in top])))}
    return Telling(
        wetten_alle=len(alle), artikelen_alle=artikelen_alle, wetten=len(per_wet),
        artikelen=sum(n for _wid, n in per_wet.values()),
        eerste_id=min((wid for wid, _n in per_wet.values()), default=0),
        grootste=tuple(Wet(wid, wet_id, namen[wid].wet, namen[wid].titel, n) for wet_id, (wid, n) in top if wid in namen))


def _scan(db: Session) -> dict[str, Telling]:
    codes = db.scalars(select(Stelsel.code)).all()
    return {c: t for c in codes if (t := _tel(db, c)) is not None}


def per_stelsel(db: Session, vernieuw: bool = False) -> dict[str, Telling]:
    """Per stelsel met wetteksten zijn `Telling`, zonder de stelsels die nu verborgen zijn. Hetzelfde object tot de
    volgende verversing. De scan zelf gaat altijd over alles, zodat beide varianten er één delen."""
    with verborgen.als(()):
        alles = verversen.vers(_cache, db, _scan, vernieuw)
    codes = verborgen.nu()
    if not codes:
        return alles
    bewaard = _zicht.get(codes)
    if bewaard is None or bewaard[0] is not alles:
        bewaard = _zicht[codes] = (alles, {c: t for c, t in alles.items() if c not in codes})
    return bewaard[1]
