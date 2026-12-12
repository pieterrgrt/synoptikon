"""Uitspraken: lijst per stelsel en gerecht, en per uitspraak het citatienetwerk (verwijst naar · geciteerd door)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..db import get_session
from ..models import Gerecht, Uitspraak
from ..services import uitspraken as dienst
from ..services.artikelen import Ref
from . import render

router = APIRouter()
PER = 50


@router.get("/uitspraken")
def overzicht(request: Request, stelsel: str = "", gerecht: str = "", q: str = "", p: int = 1,
              db: Session = Depends(get_session)):
    p = max(p, 1)
    rijen, totaal = dienst.lijst(db, stelsel.upper() or None, gerecht or None, q.strip(), p, PER)
    return render(request, "uitspraken.html", rijen=rijen, totaal=totaal, p=p, per=PER, stelsel=stelsel.upper(),
                  gerecht=gerecht, q=q, gerechten=dienst.gerechten_per_stelsel(db),
                  top=dienst.meest_geciteerd(db, stelsel.upper() or None, 10) if not q and p == 1 else [])


@router.get("/uitspraken/{uid}")
def uitspraak(request: Request, uid: int, db: Session = Depends(get_session)):
    u = db.get(Uitspraak, uid)
    if u is None:
        raise HTTPException(404)
    n = dienst.netwerk(db, u)
    wetten = [Ref(v.naar_stelsel, v.naar_nummer, v.naar_wet) for v in n.wetten]
    return render(request, "uitspraak.html", u=u, n=n, wetten=wetten,
                  gerecht=db.get(Gerecht, u.gerecht_code) if u.gerecht_code else None)
