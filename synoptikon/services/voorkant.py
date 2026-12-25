"""De ringen rond de wereldbol op de openbare voorkant (/wachtlijst): echte artikelen uit de database, één ring per
laag van het recht. Binnen: nationaal recht (de correspondenties: dezelfde rechtsvraag in NL, DE en FR). Midden:
Europees recht (een vaste keuze uit de verdragen, het Handvest en Rome I). Een ring voor internationaal recht komt
er pas als er een stelsel met die laag is; tot dan is hij er niet, in plaats van met voorbeeldtekst.

Alles wordt letterlijk uit wettekst_artikel geciteerd; een artikel dat niet is ingelezen, valt weg."""
from __future__ import annotations

import re
import time
from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import verborgen
from ..models import Correspondentie
from . import correspondentie as corr
from .artikelen import Ref, citeer

# Europees recht in de middelste ring: (wet, artikel).
EUROPEES = [("VWEU", "18"), ("Handvest", "8"), ("VWEU", "101"), ("Handvest", "17"), ("Rome I", "3"),
            ("VWEU", "45"), ("Handvest", "47"), ("VWEU", "267"), ("Handvest", "7")]
NATIONAAL_MAX = 12
_LENGTE = 110


@dataclass
class Kaart:
    code: str        # stelselcode, voor de vlag
    ref: str         # vindplaats zoals men citeert
    regel: str       # begin van de tekst, afgekort
    tekst: str       # het hele artikel (voor het paneel bij tikken)
    taal: str | None # taal van de tekst
    thema: str | None
    url: str | None  # officiële bron


def _regel(tekst: str) -> str:
    t = re.sub(r"^\s*(?:\(\d+\)|\d+\.)\s*", "", tekst)  # lidnummer vooraan weg
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= _LENGTE:
        return t
    return t[:_LENGTE].rsplit(" ", 1)[0].rstrip(",;:") + " …"


def _kaart(db: Session, ref: Ref, thema: str | None = None) -> Kaart | None:
    wa = corr.wettekst_artikel(db, ref)
    if wa is None or not (wa.tekst or "").strip():
        return None
    w = wa.wettekst
    return Kaart(ref.stelsel, citeer(ref.stelsel, ref.nummer, ref.wet), _regel(wa.tekst), wa.tekst.strip()[:1500],
                 w.taal, thema, w.bron_url)


_cache: dict[tuple, tuple[float, dict]] = {}


def ringen(db: Session) -> dict[str, list[dict]]:
    """{laag: [kaart, …]}, alleen lagen met kaarten. Een uur bewaard per rechtstaal (de EU-teksten volgen die)."""
    from ..i18n import rechtstaal

    sleutel = (rechtstaal() or "", verborgen.nu())
    if sleutel in _cache and time.monotonic() - _cache[sleutel][0] < 3600:
        return _cache[sleutel][1]
    waarde = _bouw(db)
    _cache[sleutel] = (time.monotonic(), waarde)
    return waarde


def _bouw(db: Session) -> dict[str, list[dict]]:
    nationaal: list[Kaart] = []
    q = select(Correspondentie).options(selectinload(Correspondentie.artikelen)).order_by(Correspondentie.id)
    for c in db.scalars(q):
        gezien = set()
        for a in sorted(c.artikelen, key=lambda a: a.volgorde):
            if a.stelsel_code in gezien:
                continue
            k = _kaart(db, Ref(a.stelsel_code, a.nummer, a.wet), c.titel)
            if k:
                gezien.add(a.stelsel_code)
                nationaal.append(k)
        if len(nationaal) >= NATIONAAL_MAX:
            break
    europees = [k for k in (_kaart(db, Ref("EU", nr, wet)) for wet, nr in EUROPEES) if k]
    uit = {"nationaal": nationaal[:NATIONAAL_MAX], "europees": europees}
    return {laag: [asdict(k) for k in kaarten] for laag, kaarten in uit.items() if kaarten}
