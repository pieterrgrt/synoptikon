"""Uitspraken: lijst per stelsel en gerecht, en per uitspraak het citatienetwerk (verwijst naar · geciteerd door)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..db import get_session
from ..models import Gerecht, Uitspraak
from ..services import precedent, uitspraken as dienst
from ..services.artikelen import Ref
from . import render

router = APIRouter()
PER = 50


@router.get("/uitspraken")
def overzicht(request: Request, stelsel: str = "", gerecht: str = "", q: str = "", p: int = 1,
              db: Session = Depends(get_session)):
    p = max(p, 1)
    stelsel_code = stelsel.upper() or None
    rijen, totaal = dienst.lijst(db, stelsel_code, gerecht or None, q.strip(), p, PER)
    maximum = 20 if stelsel_code in dienst.COMMON_LAW_STELSELS else 10
    return render(request, "uitspraken.html", rijen=rijen, totaal=totaal, p=p, per=PER, stelsel=stelsel.upper(),
                  gerecht=gerecht, q=q, gerechten=dienst.gerechten_per_niveau(db),
                  top=dienst.meest_geciteerd(db, stelsel_code, maximum) if not q and p == 1 else [])


@router.get("/uitspraken/{uid}")
def uitspraak(request: Request, uid: int, behandeling: str = "", db: Session = Depends(get_session)):
    u = db.get(Uitspraak, uid)
    if u is None:
        raise HTTPException(404)
    n = dienst.netwerk(db, u)
    wetten = [Ref(v.naar_stelsel, v.naar_nummer, v.naar_wet) for v in n.wetten]
    aanwezig = [naam for naam, _ in dienst.BEHANDELINGEN if naam in set(n.behandelingen.values())]
    gekozen = behandeling.strip()
    geciteerd_door = [d for d in n.geciteerd_door
                      if not gekozen or n.behandelingen.get(d.id) == gekozen]
    overruled_door = dienst.overruled_door(db, u) if dienst.status(db, u) == "overruled" else []
    return render(request, "uitspraak.html", u=u, n=n, wetten=wetten,
                  gerecht=db.get(Gerecht, u.gerecht_code) if u.gerecht_code else None,
                  is_common_law=u.stelsel_code in dienst.COMMON_LAW_STELSELS,
                  parallellen=dienst.parallellen(u), overruled_door=overruled_door,
                  werking=precedent.werking_overzicht(db, u),
                  aanwezig=aanwezig, behandeling=gekozen, geciteerd_door=geciteerd_door)
