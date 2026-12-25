"""Uitspraken: lijst per stelsel en gerecht, en per uitspraak het citatienetwerk (verwijst naar · geciteerd door)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_session
from ..models import Gerecht, Uitspraak, Verwijzing
from ..services import leading_cases, precedent, uitspraaktekst
from ..services import uitspraken as dienst
from ..services.artikelen import Ref
from . import markeringen, render

router = APIRouter()
PER = 50
# Stelsels waarvan de uitspraakpagina de common-law-weergave krijgt (zaaknaam, parallelle citaties, werking, behandeling).
COMMON_LAW = ("EN", "US", "CA", "AU", "NZ", "IE", "SG", "HK", "IN")
TOP_COMMON_LAW = 20


@router.get("/uitspraken")
def overzicht(request: Request, stelsel: str = "", gerecht: str = "", q: str = "", p: int = 1,
              db: Session = Depends(get_session)):
    p = max(p, 1)
    st = stelsel.upper()
    rijen, totaal = dienst.lijst(db, stelsel.upper() or None, gerecht or None, q.strip(), p, PER)
    common_law = st in COMMON_LAW
    gerechten = dienst.gerechten_per_stelsel(db)
    niveaus: list[tuple[int, list]] = []
    if common_law:
        # Alleen het gekozen stelsel, per niveau (1 = hoogste rechter); gerechten zonder uitspraken blijven weg.
        for g, n in gerechten.get(st, []):
            if n:
                if not niveaus or niveaus[-1][0] != g.niveau:
                    niveaus.append((g.niveau, []))
                niveaus[-1][1].append((g, n))
    top = []
    if not q and p == 1:
        top = dienst.meest_geciteerd(db, st or None, TOP_COMMON_LAW if common_law else 10)
    return render(request, "uitspraken.html", rijen=rijen, totaal=totaal, p=p, per=PER, stelsel=st,
                  gerecht=gerecht, q=q, gerechten={} if common_law else gerechten, top=top,
                  common_law=common_law, niveaus=niveaus)


@router.get("/uitspraken/{uid}")
def uitspraak(request: Request, uid: int, b: str = "", db: Session = Depends(get_session)):
    u = db.get(Uitspraak, uid)
    if u is None:
        raise HTTPException(404)
    n = dienst.netwerk(db, u)
    wetten = [Ref(v.naar_stelsel, v.naar_nummer, v.naar_wet) for v in n.wetten]
    ctx: dict = {}
    if u.stelsel_code in COMMON_LAW:
        # Behandeling per citerende uitspraak (overruled gaat voor), voor de label en het filter.
        behandeld: dict[int, str] = {}
        for van_id, beh in db.execute(select(Verwijzing.van_id, Verwijzing.behandeling).where(
                Verwijzing.naar_uitspraak_id == u.id, Verwijzing.behandeling.is_not(None))):
            if behandeld.get(van_id) != "overruled":
                behandeld[van_id] = beh
        door = n.geciteerd_door
        if b:
            door = [d for d in door if behandeld.get(d.id) == b]
        overruled_door = None
        if dienst.status(db, u) == "overruled":
            overruled_door = next((d for d in n.geciteerd_door if behandeld.get(d.id) == "overruled"), None)
        werking = precedent.werking_overzicht(db, u)
        ctx = dict(common_law=True, parallel=dienst.parallellen(u), behandeld=behandeld, door=door, b=b,
                   behandelingen=sorted(set(behandeld.values())), overruled_door=overruled_door,
                   bindend=werking["bindend"], overtuigend=werking["overtuigend"])
    return render(request, "uitspraak.html", u=u, eigen_samenvatting=leading_cases.is_eigen_samenvatting(u), n=n, wetten=wetten,
                  lees=uitspraaktekst.opmaak(u.tekst), **markeringen.context_uitspraak(request, db, u),
                  gerecht=db.get(Gerecht, u.gerecht_code) if u.gerecht_code else None, **ctx)
