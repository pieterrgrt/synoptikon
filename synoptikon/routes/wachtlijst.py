"""Wachtlijst voor de opening: een e-mailadres achterlaten of weer weghalen. Zonder inloggen bereikbaar
(main._OPEN_PADEN); een anonieme bezoeker van / komt hier terecht.

Een nieuw adres krijgt meteen een bevestiging (services/mail.py), op de achtergrond zodat de pagina niet op de
mailserver wacht. Wie zich opnieuw aanmeldt krijgt geen tweede: zo is het formulier geen manier om iemand te bestoken,
en een uurmaximum (mail.PER_UUR) vangt de rest. De afmeldlink opent de pagina met het adres al ingevuld."""
from __future__ import annotations

import re

from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import i18n
from ..config import settings
from ..db import get_session
from ..i18n import _
from ..models import Wachtlijst
from ..services import bibliotheek, doorsnede, mail, voorkant
from . import render

router = APIRouter()

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _adres(email: str) -> str | None:
    email = email.strip().lower()
    return email if len(email) <= 254 and _EMAIL.match(email) else None


def _voorkant(db: Session) -> dict:
    """De bol met de ringen (services/voorkant.py) en de cijfers van de bibliotheek."""
    return {"bib": bibliotheek.overzicht(db), "bol": bibliotheek.bol_aanwezig(), "ringen": voorkant.ringen(db),
            "huizen": doorsnede.huizen(db),
            "openbaar": True, "demo_aan": settings.demo, "bevestigen": mail.aan()}


@router.get("/wachtlijst")
def pagina(request: Request, stand: str = "", email: str = "", db: Session = Depends(get_session)):
    # `email` komt uit de afmeldlink in de bevestiging: dan staat het adres al klaar voor 'Van de lijst halen'.
    return render(request, "wachtlijst.html", stand=stand if stand in ("op", "af") else "", fout=None,
                  email=email[:254] if _adres(email) else "", **_voorkant(db))


def bevestiging(adres: str) -> tuple[str, str]:
    """Onderwerp en tekst, in de taal van het verzoek."""
    link = f"{settings.publieke_url}/wachtlijst?email={quote(adres)}#aanmelden"
    onderwerp = _("Je staat op de wachtlijst van Synoptikon")
    tekst = "\n\n".join([
        _("Je hebt dit adres op de wachtlijst van Synoptikon gezet."),
        _("Zodra Synoptikon opengaat, krijg je daarover één bericht. Daarna wordt je adres gewist; tot dan wordt het "
          "nergens anders voor gebruikt."),
        _("Wil je er niet meer op staan, of heb jij je niet aangemeld? Haal het adres hier weg:") + "\n" + link,
        "Synoptikon",
    ]) + "\n"
    return onderwerp, tekst


@router.post("/wachtlijst")
def aanmelden(request: Request, taken: BackgroundTasks, email: str = Form(""), actie: str = Form("op"),
              website: str = Form(""), db: Session = Depends(get_session)):
    if website:  # verborgen veld: alleen bots vullen het in
        return RedirectResponse("/wachtlijst?stand=op", status_code=303)
    adres = _adres(email)
    if adres is None:
        return render(request, "wachtlijst.html", status_code=400, stand="", fout=_("Ongeldig e-mailadres."),
                      email=email[:254], **_voorkant(db))
    if actie == "af":
        db.execute(delete(Wachtlijst).where(Wachtlijst.email == adres))
        return RedirectResponse("/wachtlijst?stand=af", status_code=303)
    # Al aangemeld geeft hetzelfde antwoord, zodat de pagina niet verraadt wie erop staat.
    if db.scalar(select(Wachtlijst.id).where(Wachtlijst.email == adres)) is None:
        db.add(Wachtlijst(email=adres, taal=i18n.taal()))
        if mail.aan() and mail.mag_nog():
            taken.add_task(mail.stuur, adres, *bevestiging(adres))
    return RedirectResponse("/wachtlijst?stand=op", status_code=303)
