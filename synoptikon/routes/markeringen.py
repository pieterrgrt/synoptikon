"""Markeren in een artikel of uitspraak: tekst selecteren, een soort kiezen, bewaren (static/js/markeren.js).

De markeringen zijn van het profiel. Ze kleuren de tekst (`markeer`-filter) en zijn materiaal voor kaarten
(services/markeringen.py, services/leren.py)."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..auth import huidig_profiel
from ..db import get_session
from ..models import MARKERINGSOORTEN, Markering
from ..services import markeringen, vakken
from ..services.artikelen import Ref, ref_uit_bron

router = APIRouter()


def _pid(request: Request) -> int:
    p = huidig_profiel(request)
    return p.id if p is not None else 1


def context_artikel(db: Session, pid: int, ref: Ref, tekst) -> dict:
    """Voor artikel.html: de markeringen bij het artikel. Nieuwe hangen altijd aan het artikel, zodat je ze ook in de doorlopende
    wetsweergave ziet; staat er een eigen bron op de pagina, dan horen de markeringen van die bron erbij."""
    ms = markeringen.van_artikel(db, pid, ref.stelsel, ref.wet, ref.nummer)
    m = re.fullmatch(r"/bronnen/(\d+)", getattr(tekst, "url", "") or "") if tekst is not None else None
    if m:
        ms = markeringen.van_bron(db, pid, int(m.group(1))) + ms
    return dict(markeringen=ms,
                markeer=dict(stelsel=ref.stelsel, wet=ref.wet or "", nummer=ref.nummer, vak=vakken.kies(db, pid, "", ref.stelsel, ref.wet, ref.nummer) or ""))


def context_wet(request: Request, db: Session, stelsel: str, artikelen: list, ws: dict) -> dict:
    """Voor een pagina met veel artikelen: de markeringen per (wet, nummer) en het vak dat klaarstaat."""
    pid = _pid(request)
    in_beeld = [ws[i] for i in {a.wettekst_id for a in artikelen} if i in ws]
    gewoon, los = markeringen.per_artikel(db, pid, stelsel), markeringen.per_losse_wet(db, pid, in_beeld)

    def van(w, nummer: str) -> list:
        return los.get((markeringen.los_sleutel(w), nummer), []) if markeringen.is_los(w) else gewoon.get((w.wet or None, nummer), [])

    eerste = artikelen[0] if artikelen else None
    w = ws.get(eerste.wettekst_id) if eerste else None
    return dict(markeringen_van=van, losse_wet=lambda w: markeringen.los_sleutel(w) if markeringen.is_los(w) else None,
                markeervak=vakken.kies(db, pid, "", stelsel, w.wet if w else None, eerste.nummer if eerste else None) or "")


def context_uitspraak(request: Request, db: Session, u) -> dict:
    pid = _pid(request)
    return dict(markeringen=markeringen.van_uitspraak(db, pid, u.id),
                markeer=dict(uitspraak=u.id, vak=vakken.kies(db, pid, "", u.stelsel_code) or ""))


def context_bron(db: Session, pid: int, bron_id: int, stelsel: str | None = None, wet: str | None = None, nummer: str | None = None) -> dict:
    from ..models import Bron

    b = db.get(Bron, bron_id)
    ms = markeringen.van_bron(db, pid, bron_id)
    if b is not None and b.soort == "wet" and (r := ref_uit_bron(b)) and r.nummer:
        ms = ms + markeringen.van_artikel(db, pid, r.stelsel, r.wet, r.nummer)  # op de artikelpagina gezet
    return dict(markeringen=ms,
                markeer=dict(bron=bron_id, vak=vakken.kies(db, pid, "", stelsel or (b.stelsel_code if b else None), wet, nummer) or ""))


@router.post("/markeringen")
def nieuw(request: Request, quote: str = Form(...), voor: str = Form(""), na: str = Form(""), soort: str = Form("kern"),
          notitie: str = Form(""), vak: str = Form(""), bron_id: int | None = Form(None),
          uitspraak_id: int | None = Form(None), stelsel: str = Form(""), wet: str = Form(""), wet_id: str = Form(""),
          nummer: str = Form(""), db: Session = Depends(get_session)):
    pid = _pid(request)
    m = markeringen.maak(db, pid, quote, voor, na, soort, vak, notitie, bron_id, stelsel, wet, nummer, uitspraak_id, wet_id or None)
    if m is None:
        raise HTTPException(422)
    vakken.onthoud(db, pid, m.vak)
    from ..services import leren
    nieuw = leren.clozes_bij_markering(db, m)  # een voorwaarde in een artikel dat al kaarten heeft: meteen een cloze
    return JSONResponse({"id": m.id, "kaarten": len(nieuw)})


def _eigen(request: Request, db: Session, mid: int) -> Markering:
    m = db.get(Markering, mid)
    if m is None or m.profiel_id != _pid(request):
        raise HTTPException(404)
    return m


async def _velden(request: Request) -> dict:
    """Het formulier zoals verstuurd: `Form(None)` maakt van een leeg veld None, en dan is wissen niet van weglaten te onderscheiden."""
    return dict(await request.form())


@router.post("/markeringen/{mid}")
def wijzig(request: Request, mid: int, velden: dict = Depends(_velden), db: Session = Depends(get_session)):
    m = _eigen(request, db, mid)
    soort, notitie, vak, terug = velden.get("soort"), velden.get("notitie"), velden.get("vak"), velden.get("terug", "")
    if soort in MARKERINGSOORTEN:
        m.soort = soort
        if soort == "voorwaarde":
            from ..services import leren
            leren.clozes_bij_markering(db, m)
    if notitie is not None:
        m.notitie = notitie.strip() or None
    if vak is not None:
        m.vak = vak.strip() or None
    return _terug(terug, m)


@router.post("/markeringen/{mid}/verwijder")
def verwijder(request: Request, mid: int, terug: str = Form(""), db: Session = Depends(get_session)):
    m = _eigen(request, db, mid)
    db.delete(m)
    return _terug(terug, None)


def _terug(terug: str, m):
    if terug.startswith("/") and not terug.startswith("//"):
        return RedirectResponse(terug, status_code=303)
    return JSONResponse({"id": m.id if m else None})
