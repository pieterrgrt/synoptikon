"""Een hele wet zelf toevoegen, corrigeren, vrijgeven of verwijderen (#516). Alleen de beheerder; zie services/eigen_wet.py."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..auth import is_beheerder
from ..db import get_session
from ..importers import bronnen_wereld
from ..models import Stelsel, Wettekst
from ..services import eigen_wet
from . import render

router = APIRouter()


def _beheer(request: Request) -> None:
    if not is_beheerder(request):
        raise HTTPException(403)


def _stelsel(db: Session, code: str) -> Stelsel:
    """Het stelsel; een stelsel dat alleen in de inventaris staat krijgt hier zijn rij (inactief, dus buiten de ronde)."""
    s = db.get(Stelsel, code)
    if s is not None:
        return s
    inv = bronnen_wereld.per_code().get(code)
    if inv is None:
        raise HTTPException(404)
    s = Stelsel(code=code, naam=inv.naam, taal="en", actief=False, soort=inv.soort, ouder=inv.ouder, iso=inv.iso, volgorde=9000)
    db.add(s)
    db.commit()
    return s


def _eigen(db: Session, code: str, wid: int) -> Wettekst:
    w = db.get(Wettekst, wid)
    if w is None or w.stelsel_code != code or not w.eigen:
        raise HTTPException(404)
    return w


async def _tekst(tekst: str, bestand: UploadFile | None) -> tuple[str, str | None]:
    """De tekst uit het bestand als dat er is, anders de geplakte tekst; (tekst, foutmelding)."""
    if bestand is not None and bestand.filename:
        inhoud = await bestand.read(eigen_wet.MAX_BYTES + 1)
        try:
            return eigen_wet.tekst_uit_bestand(bestand.filename, inhoud), None
        except eigen_wet.Fout as e:
            return tekst, str(e)
    return tekst, None


def _form(request, stelsel: Stelsel, w: Wettekst | None, velden: dict, voorbeeld=None, fout: str | None = None, db: Session | None = None):
    return render(request, "eigen_wet.html", stelsel=stelsel, w=w, v=velden, voorbeeld=voorbeeld, fout=fout,
                  lijst=eigen_wet.van_stelsel(db, stelsel.code) if db is not None else [], max_mb=eigen_wet.MAX_BYTES // 1024 // 1024,
                  typen=", ".join(eigen_wet.TYPEN))


@router.get("/dekking/wet/{code}")
def nieuw(request: Request, code: str, db: Session = Depends(get_session)):
    _beheer(request)
    s = _stelsel(db, code)
    return _form(request, s, None, dict(titel="", taal=s.taal, bron_url="", versie="", voorwaarden="", afkorting="", tekst=""), db=db)


@router.post("/dekking/wet/{code}")
async def toevoegen(request: Request, code: str, actie: str = Form("voorbeeld"), titel: str = Form(""), taal: str = Form(""),
                    bron_url: str = Form(""), versie: str = Form(""), voorwaarden: str = Form(""), afkorting: str = Form(""),
                    tekst: str = Form(""), bestand: UploadFile | None = None, db: Session = Depends(get_session)):
    _beheer(request)
    s = _stelsel(db, code)
    tekst, fout = await _tekst(tekst, bestand)
    v = dict(titel=titel, taal=taal, bron_url=bron_url, versie=versie, voorwaarden=voorwaarden, afkorting=afkorting, tekst=tekst)
    if fout:
        return _form(request, s, None, v, fout=fout, db=db)
    try:
        if not titel.strip():
            raise eigen_wet.Fout("Geef de wet een titel.")
        voorbeeld = eigen_wet.lees(tekst)
        if actie == "opslaan":
            w = eigen_wet.maak(db, code, titel, taal or s.taal, bron_url, versie, voorwaarden, voorbeeld.artikelen, afkorting)
            return RedirectResponse(f"/dekking/wet/{code}/{w.id}?bewaard=1", status_code=303)
    except eigen_wet.Fout as e:
        return _form(request, s, None, v, fout=str(e), db=db)
    return _form(request, s, None, v, voorbeeld=voorbeeld, db=db)


@router.get("/dekking/wet/{code}/{wid}")
def corrigeren(request: Request, code: str, wid: int, bewaard: int = 0, db: Session = Depends(get_session)):
    _beheer(request)
    w = _eigen(db, code, wid)
    s = _stelsel(db, code)
    v = dict(titel=w.titel, taal=w.taal or s.taal, bron_url=w.bron_url or "", versie=w.versie, voorwaarden=w.voorbehoud or "",
             afkorting=w.wet or "", tekst=eigen_wet.als_tekst(w))
    return _form(request, s, w, v, db=db) if not bewaard else _form(request, s, w, v | {"bewaard": True}, db=db)


@router.post("/dekking/wet/{code}/{wid}")
async def bijwerken(request: Request, code: str, wid: int, actie: str = Form("voorbeeld"), titel: str = Form(""), taal: str = Form(""),
                    bron_url: str = Form(""), versie: str = Form(""), voorwaarden: str = Form(""), afkorting: str = Form(""),
                    tekst: str = Form(""), bestand: UploadFile | None = None, db: Session = Depends(get_session)):
    _beheer(request)
    w = _eigen(db, code, wid)
    s = _stelsel(db, code)
    tekst, fout = await _tekst(tekst, bestand)
    v = dict(titel=titel, taal=taal, bron_url=bron_url, versie=versie, voorwaarden=voorwaarden, afkorting=afkorting, tekst=tekst)
    if fout:
        return _form(request, s, w, v, fout=fout, db=db)
    try:
        if not titel.strip():
            raise eigen_wet.Fout("Geef de wet een titel.")
        voorbeeld = eigen_wet.lees(tekst)
        if actie == "opslaan":
            w.titel, w.taal, w.bron_url = titel.strip()[:300], taal.strip()[:5] or None, bron_url.strip()[:500] or None
            w.versie, w.voorbehoud, w.wet = (versie.strip() or w.versie)[:40], voorwaarden.strip()[:2000] or None, afkorting.strip()[:60] or None
            eigen_wet.vervang(db, w, voorbeeld.artikelen)
            return RedirectResponse(f"/dekking/wet/{code}/{wid}?bewaard=1", status_code=303)
    except eigen_wet.Fout as e:
        return _form(request, s, w, v, fout=str(e), db=db)
    return _form(request, s, w, v, voorbeeld=voorbeeld, db=db)


@router.post("/dekking/wet/{code}/{wid}/vrij")
def vrijgeven(request: Request, code: str, wid: int, vrij: int = Form(0), db: Session = Depends(get_session)):
    _beheer(request)
    w = _eigen(db, code, wid)
    w.vrij = bool(vrij)
    db.commit()
    eigen_wet._verouderd()
    return RedirectResponse(f"/dekking/wet/{code}/{wid}", status_code=303)


@router.post("/dekking/wet/{code}/{wid}/weg")
def weghalen(request: Request, code: str, wid: int, db: Session = Depends(get_session)):
    _beheer(request)
    w = _eigen(db, code, wid)
    db.delete(w)
    db.commit()
    eigen_wet._verouderd()
    return RedirectResponse(f"/dekking/wet/{code}", status_code=303)
