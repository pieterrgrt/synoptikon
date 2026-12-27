"""Profielen: eigen profiel (naam, taal, mijn stelsels, wachtwoord, verwijderen), beheer van alle profielen, taalkeuze,
en de stap /welkom bij de eerste keer inloggen (welke stelsels gebruik je?).

Verwijderen wist het profiel en via ON DELETE CASCADE alles wat het bijhoudt. Een van de vaste plekken 1–5 komt meteen
leeg terug (db.lege_plek)."""
from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import auth, sso
from ..config import settings
from ..db import get_session, lege_plek
from ..i18n import BRONTAAL, TALEN, _
from ..models import AANTAL_PROFIELEN, ROLLEN, Profiel
from ..services import claude, gelezen, opzoeken, stelselkeuze, wereldkaart
from ..services.helpers import actieve_stelsels
from . import render

router = APIRouter()

MIN_LENGTE = 10


def _terug(terug: str) -> str:
    return terug if terug.startswith("/") and not terug.startswith("//") else "/"


def _mijn(request: Request, db: Session) -> Profiel:
    p = auth.huidig_profiel(request)
    if p is None:
        raise HTTPException(401)
    return db.get(Profiel, p.id)


def _beheerder(request: Request) -> None:
    p = auth.huidig_profiel(request)
    if p is None or not p.is_beheerder:
        raise HTTPException(403, _("Alleen de beheerder beheert profielen."))


def _wachtwoord_fout(nieuw: str, nogmaals: str) -> str | None:
    if len(nieuw) < MIN_LENGTE:
        return _("Een wachtwoord heeft minstens {n} tekens.", n=MIN_LENGTE)
    if nieuw != nogmaals:
        return _("De wachtwoorden verschillen.")
    return None


def gebruikersnaam_fout(db: Session, gebruikersnaam: str, pid: int | None = None) -> str | None:
    """Geldig en nog vrij (`pid`: het profiel zelf telt niet mee)."""
    if not gebruikersnaam or not gebruikersnaam.replace("-", "").replace(".", "").replace("_", "").isalnum():
        return _("Een gebruikersnaam bestaat uit letters, cijfers, punt, streepje of liggend streepje.")
    if db.scalar(select(func.count()).select_from(Profiel).where(
            func.lower(Profiel.gebruikersnaam) == gebruikersnaam, Profiel.id != (pid or 0))):
        return _("Die gebruikersnaam is al in gebruik.")
    return None


def _cookie(resp, p: Profiel) -> None:
    resp.set_cookie(auth.COOKIE, auth.maak_sessie_token(p), max_age=settings.session_days * 86400,
                    httponly=True, secure=settings.cookie_secure, samesite="lax", path="/")


@router.post("/taal")
def kies_taal(request: Request, taal: str = Form(...), terug: str = Form("/"), db: Session = Depends(get_session)):
    if taal not in TALEN:
        raise HTTPException(400)
    p = auth.huidig_profiel(request) if auth.is_ingelogd(request) else None
    if p is not None:
        db.get(Profiel, p.id).taal = taal
    resp = RedirectResponse(_terug(terug), status_code=303)
    resp.set_cookie("taal", taal, max_age=365 * 86400, secure=settings.cookie_secure, samesite="lax", path="/")
    return resp


@router.post("/taal/inhoud")
def inhoud_origineel(origineel: str = Form("0"), terug: str = Form("/")):
    """Vertaalde inhoud tonen of de Nederlandse oorspronkelijke tekst."""
    resp = RedirectResponse(_terug(terug), status_code=303)
    if origineel == "1":
        resp.set_cookie("inhoud", "origineel", max_age=365 * 86400, secure=settings.cookie_secure, samesite="lax", path="/")
    else:
        resp.delete_cookie("inhoud", path="/")
    return resp


def _wk_stand(db: Session, p: Profiel) -> dict:
    """Voor het blok Wunderkammer op /profiel: is de koppeling ingesteld, en wat staat er in herhaling."""
    from ..models import Kaart, KaartStand, Leerlijst

    n = db.scalar(select(func.count()).select_from(KaartStand).join(Kaart).join(Leerlijst).where(Leerlijst.profiel_id == p.id)) or 0
    return dict(wk_ingesteld=settings.wk_ingesteld, wk_voor=settings.wk_voor(p), wk_url=settings.wk_url, wk_herhaling=n)


def _kiezer(db: Session, p: Profiel) -> dict:
    """Voor de stelselkiezer: de beschikbare (actieve) stelsels en wat gekozen is (zonder keuze: alles)."""
    beschikbaar = actieve_stelsels(db)
    codes = p.stelsel_codes
    # Kaart: landvorm → het stelsel van dat land, eerst op code, anders op ISO-code.
    op_code = {s.iso: s for s in beschikbaar if s.iso and not s.ouder} | {s.code: s for s in beschikbaar}
    # Vormen zonder stelsel onderop: anders ligt het hele VK over Engeland en is dat niet aan te tikken.
    kaart = sorted(((pad, op_code.get(code)) for code, pad in wereldkaart.paden().items()), key=lambda x: x[1] is not None)
    return dict(kaart=kaart, kaart_maat=(wereldkaart.BREEDTE, wereldkaart.HOOGTE), beschikbaar=beschikbaar, gekozen=set(codes if codes is not None else (s.code for s in beschikbaar)))


@router.get("/profiel")
def profiel(request: Request, db: Session = Depends(get_session), klaar: str = ""):
    p = _mijn(request, db)
    return render(request, "profiel.html", p=p, fout=None, klaar=klaar, **_wk_stand(db, p), **_kiezer(db, p))


@router.post("/profiel/stelsels")
async def profiel_stelsels(request: Request, db: Session = Depends(get_session)):
    p = _mijn(request, db)
    form = await request.form()
    stelselkeuze.bewaar(db, p.id, form.getlist("stelsel"))
    volgende = str(form.get("volgende") or "")
    if volgende:
        return RedirectResponse(_terug(volgende), status_code=303)
    return RedirectResponse("/profiel?klaar=stelsels#stelsels", status_code=303)


@router.get("/welkom")
def welkom(request: Request, volgende: str = "/", db: Session = Depends(get_session)):
    """Eerste keer ingelogd zonder keuze: welke stelsels gebruik je? Voorstel naar de taal van het profiel."""
    p = _mijn(request, db)
    k = _kiezer(db, p)
    if p.stelsels is None:
        k["gekozen"] = set(stelselkeuze.voorstel(db, p.taal))
    return render(request, "welkom.html", p=p, terug=_terug(volgende), **k)


@router.post("/profiel/gegevens")
def profiel_gegevens(request: Request, naam: str = Form(...), taal: str = Form(...), rechtstaal: str = Form(""),
                     inhoudstaal: str | None = Form(None), achtergrond: str | None = Form(None), db: Session = Depends(get_session)):
    p = _mijn(request, db)
    p.naam = naam.strip()[:80] or p.naam
    if taal in TALEN:
        p.taal = taal
    # Leeg = de rechtstaal volgt de interfacetaal; dat is het oude gedrag.
    p.rechtstaal = rechtstaal if rechtstaal in TALEN else None
    if inhoudstaal is not None and p.mag_bewerken:
        p.inhoudstaal = inhoudstaal if inhoudstaal in TALEN and inhoudstaal != BRONTAAL else None
    if achtergrond is not None:  # een formulier zonder het veld laat het staan
        p.achtergrond = achtergrond.strip()[:1000] or None
    resp = RedirectResponse("/profiel?klaar=gegevens", status_code=303)
    resp.set_cookie("taal", p.taal, max_age=365 * 86400, secure=settings.cookie_secure, samesite="lax", path="/")
    return resp


@router.post("/profiel/vakken")
def profiel_vakken(request: Request, vakken: str = Form(""), db: Session = Depends(get_session)):
    from ..services.vakken import lees

    _mijn(request, db).vakken = lees(vakken)
    return RedirectResponse("/profiel?klaar=vakken#vakken", status_code=303)


@router.post("/profiel/wunderkammer")
def profiel_wunderkammer(request: Request, aan: str = Form(""), db: Session = Depends(get_session)):
    p = _mijn(request, db)
    if not settings.wk_voor(p):
        raise HTTPException(404)
    p.wunderkammer = aan == "1"
    if p.wunderkammer:
        from ..services import wk

        wk.meld()  # Wunderkammer meteen laten ophalen
    return RedirectResponse("/profiel?klaar=wunderkammer#wunderkammer", status_code=303)


@router.post("/profiel/gelezen/wissen")
def profiel_gelezen_wissen(request: Request, db: Session = Depends(get_session)):
    p = _mijn(request, db)
    gelezen.wis(db, p.id)
    return RedirectResponse("/profiel?klaar=gelezen", status_code=303)


@router.post("/profiel/opzoekingen/wissen")
def profiel_opzoekingen_wissen(request: Request, db: Session = Depends(get_session)):
    p = _mijn(request, db)
    opzoeken.wis(db, p.id)
    return RedirectResponse("/profiel?klaar=opzoekingen", status_code=303)


@router.post("/profiel/wachtwoord")
def profiel_wachtwoord(request: Request, huidig: str = Form(...), nieuw: str = Form(...), nogmaals: str = Form(...),
                       db: Session = Depends(get_session)):
    p = _mijn(request, db)
    fout = None
    if auth.controleer(db, p.gebruikersnaam, huidig) is None:
        fout = _("Het huidige wachtwoord klopt niet.")
    fout = fout or _wachtwoord_fout(nieuw, nogmaals)
    if fout:
        return render(request, "profiel.html", status_code=400, p=p, fout=fout, klaar="", **_wk_stand(db, p), **_kiezer(db, p))
    p.wachtwoord_hash = auth.hash_password(nieuw)
    p.sessie_versie += 1  # andere apparaten opnieuw laten inloggen
    db.flush()
    resp = RedirectResponse("/profiel?klaar=wachtwoord", status_code=303)
    _cookie(resp, p)
    return resp


def _verwijder(db: Session, p: Profiel) -> None:
    pid = p.id
    db.delete(p)
    db.flush()
    if pid <= AANTAL_PROFIELEN:
        db.add(lege_plek(pid))
        db.flush()


@router.post("/profiel/verwijderen")
def profiel_verwijderen(request: Request, wachtwoord: str = Form(""), db: Session = Depends(get_session)):
    p = _mijn(request, db)
    fout = None
    if p.is_beheerder:
        fout = _("Een beheerder kan zijn profiel niet zelf verwijderen.")
    elif auth.controleer(db, p.gebruikersnaam, wachtwoord) is None:
        fout = _("Het huidige wachtwoord klopt niet.")
    if fout:
        return render(request, "profiel.html", status_code=400, p=p, fout=None, fout_verwijderen=fout, klaar="",
                      **_wk_stand(db, p), **_kiezer(db, p))
    _verwijder(db, p)
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie(auth.COOKIE, path="/")
    sso.wis(resp, settings.sso_domein)
    return resp


@router.post("/beheer/profielen/{pid}/verwijderen")
def beheer_verwijderen(request: Request, pid: int, db: Session = Depends(get_session)):
    _beheerder(request)
    p = db.get(Profiel, pid)
    if p is None:
        raise HTTPException(404)
    if pid == auth.huidig_profiel(request).id:
        fout = _("Je kunt jezelf niet verwijderen.")
        return RedirectResponse(f"/beheer/profielen?fout={quote(fout)}#p{pid}", status_code=303)
    _verwijder(db, p)
    return RedirectResponse("/beheer/profielen?klaar=verwijderd", status_code=303)


@router.get("/beheer/profielen")
def beheer(request: Request, db: Session = Depends(get_session), klaar: str = "", fout: str = ""):
    _beheerder(request)
    profielen = db.scalars(select(Profiel).order_by(Profiel.id)).all()
    return render(request, "profielen.html", profielen=profielen, ROLLEN=ROLLEN, klaar=klaar, fout=fout,
                  ik=auth.huidig_profiel(request).id, min_lengte=MIN_LENGTE, uitgaven=claude.per_profiel(db),
                  totaal=claude.maand_uitgaven(db), budget=settings.llm_budget_usd, standaardgrens=settings.llm_profiel_usd,
                  grens=claude.grens)


def _grens(waarde: str, oud: float | None) -> float | None:
    """Leeg: de standaard; een ongeldig of negatief getal laat de oude grens staan."""
    if not waarde.strip():
        return None
    try:
        g = float(waarde.replace(",", "."))
    except ValueError:
        return oud
    return round(g, 2) if g >= 0 else oud


@router.post("/beheer/profielen/{pid}")
def beheer_opslaan(request: Request, pid: int, gebruikersnaam: str = Form(...), naam: str = Form(...), rol: str = Form(...),
                   taal: str = Form(...), actief: str = Form(""), wachtwoord: str = Form(""), llm_grens: str = Form(""),
                   db: Session = Depends(get_session)):
    _beheerder(request)
    p = db.get(Profiel, pid)
    if p is None:
        raise HTTPException(404)
    ik = auth.huidig_profiel(request).id
    gebruikersnaam = gebruikersnaam.strip().lower()
    fout = gebruikersnaam_fout(db, gebruikersnaam, pid)
    if fout:
        pass
    elif rol not in ROLLEN or taal not in TALEN:
        fout = _("Onbekende rol of taal.")
    elif pid == ik and (rol != "beheerder" or not actief):
        fout = _("Je kunt jezelf niet uitzetten of je beheerdersrol afnemen.")
    elif wachtwoord and len(wachtwoord) < MIN_LENGTE:
        fout = _("Een wachtwoord heeft minstens {n} tekens.", n=MIN_LENGTE)
    elif actief and not wachtwoord and not p.wachtwoord_hash and pid != 1:
        fout = _("Geef een wachtwoord om dit profiel aan te zetten.")
    if fout:
        return RedirectResponse(f"/beheer/profielen?fout={quote(fout)}#p{pid}", status_code=303)
    was_actief = p.actief
    p.gebruikersnaam, p.naam, p.rol, p.taal, p.actief = gebruikersnaam, naam.strip()[:80] or gebruikersnaam, rol, taal, bool(actief)
    p.llm_grens_usd = _grens(llm_grens, p.llm_grens_usd)
    if wachtwoord:
        p.wachtwoord_hash = auth.hash_password(wachtwoord)
        p.sessie_versie += 1
    elif was_actief and not p.actief:
        p.sessie_versie += 1
    db.flush()
    resp = RedirectResponse(f"/beheer/profielen?klaar={pid}#p{pid}", status_code=303)
    if pid == ik and wachtwoord:
        _cookie(resp, p)
    return resp
