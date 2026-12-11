"""Wat zonder account bereikbaar is naast de wachtlijst: de demo en de juridische pagina's (Impressum, Datenschutz,
bronnen en licenties). Alle paden staan in main._OPEN_PADEN.

De juridische teksten staan per taal in templates/juridisch/<pagina>.<taal>.html. Duits is de geldende versie
(Pieter woont in Berlijn); Nederlands en Engels zijn vertalingen, de andere interfacetalen krijgen Engels."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from .. import auth, i18n
from ..config import settings
from ..db import get_session
from ..i18n import _
from . import render

router = APIRouter()

_TALEN = ("de", "nl", "en")


def _taal() -> str:
    t = i18n.taal()
    return t if t in _TALEN else "en"


@router.get("/demo")
def demo(db: Session = Depends(get_session)):
    """Inloggen als het demoprofiel en naar de vragen."""
    if not settings.demo:
        raise HTTPException(404)
    p = auth.demo_profiel(db)
    db.commit()
    resp = RedirectResponse("/", status_code=303)
    resp.set_cookie(auth.COOKIE, auth.maak_sessie_token(p), max_age=7 * 86400, httponly=True,
                    secure=settings.cookie_secure, samesite="lax", path="/")
    return resp


def _bronnen() -> list[dict]:
    from dataclasses import asdict

    from ..services.gegevensbronnen import BRONNEN

    soorten = {"wetgeving": _("wetgeving"), "rechtspraak": _("rechtspraak"), "catalogus": _("catalogus")}
    return [dict(asdict(b), soort_label=soorten.get(b.soort, b.soort)) for b in sorted(BRONNEN, key=lambda b: (b.stelsel, b.soort, b.naam))]


def _pagina(request: Request, naam: str):
    titels = {"impressum": "Impressum", "datenschutz": _("Privacyverklaring"), "licenties": _("Bronnen en licenties")}
    extra = {}
    if naam == "licenties":
        extra = {"bronnen": _bronnen(), "niet_geverifieerd": _("niet geverifieerd"),
                 "hergebruik_label": {"open": _("hergebruik toegestaan"), "vergunning": _("vergunning nodig"),
                                      "nee": _("alleen eigen studie"), "onbekend": _("nog na te gaan")}}
    return render(request, "juridisch.html", pagina=naam, titel=titels[naam], tekst=f"juridisch/{naam}.{_taal()}.html",
                  demo_aan=settings.demo, **extra)


@router.get("/impressum")
def impressum(request: Request):
    return _pagina(request, "impressum")


@router.get("/datenschutz")
def datenschutz(request: Request):
    return _pagina(request, "datenschutz")


@router.get("/licenties")
def licenties(request: Request):
    return _pagina(request, "licenties")
