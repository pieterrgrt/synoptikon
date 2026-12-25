"""Een vraag delen via een openbare link (services/vergelijking_delen.py).

- GET /delen/<code>: alleen lezen, zonder account (pad staat in main._OPEN_PADEN); 404 bij een onbekende of ingetrokken
  code en zolang de instelling uit staat; 429 bij te veel verzoeken van één adres.
- POST /vragen/<slug>/delen en /delen/intrekken: voor wie de vraag mag bewerken (de middleware weigert een lezer)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_session
from ..models import Vraag
from ..services import vergelijking_delen as vd

router = APIRouter()


def _vraag(db: Session, slug: str) -> Vraag:
    vraag = db.scalar(select(Vraag).where(Vraag.slug == slug))
    if vraag is None:
        raise HTTPException(404)
    return vraag


@router.get("/delen/{code}")
def gedeelde_vergelijking(request: Request, code: str, db: Session = Depends(get_session)):
    adres = request.client.host if request.client else ""
    if not vd.verzoeken.toegestaan(adres):
        raise HTTPException(429, headers={"Retry-After": str(int(vd.VENSTER))})
    vraag = vd.zoek(db, code)
    if vraag is None:
        raise HTTPException(404)
    from ..main import templates  # lui, zoals routes.render: main importeert deze module

    # Bewust niet via render(): dat voegt het profiel en zijn vakken toe, en deze pagina heeft er geen.
    response = templates.TemplateResponse(request, "gedeelde_vergelijking.html", {"vraag": vraag, "delen": vd.inhoud(vraag)})
    response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    response.headers["Referrer-Policy"] = "no-referrer"  # de code staat in het adres
    response.headers["Cache-Control"] = "no-store"
    return response


@router.post("/vragen/{slug}/delen")
def delen_aan(slug: str, db: Session = Depends(get_session)):
    if not vd.aan():
        raise HTTPException(404)
    vd.deel(_vraag(db, slug))
    return RedirectResponse(f"/vragen/{slug}#delen", status_code=303)


@router.post("/vragen/{slug}/delen/intrekken")
def delen_intrekken(slug: str, db: Session = Depends(get_session)):
    vd.trek_in(_vraag(db, slug))  # ook als de instelling intussen uit staat
    return RedirectResponse(f"/vragen/{slug}#delen", status_code=303)
