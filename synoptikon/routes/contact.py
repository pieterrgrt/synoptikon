"""Contactformulier: de tweede snelle contactweg naast e-mail in het impressum (§ 5 Abs. 1 Nr. 2 DDG; HvJ C-298/07).
Zonder inloggen bereikbaar (main._OPEN_PADEN).

Het bericht gaat als mail naar het contactadres en wordt niet in de database bewaard. Het antwoordadres is dat van de
bezoeker; die krijgt zelf geen mail, zodat het formulier geen manier is om vreemden te bestoken. Verborgen veld en
uurmaximum (mail.CONTACT_PER_UUR) houden bots tegen. Lukt versturen niet, dan zegt de pagina dat en blijft de tekst staan."""
from __future__ import annotations

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from ..i18n import _
from ..services import mail
from . import render
from .wachtlijst import _adres

router = APIRouter()

ADRES = "synoptikon@regoort.me"  # hetzelfde als in templates/juridisch/impressum.*.html
NAAM_MAX, BERICHT_MAX = 100, 5000
# Hebben in een mailkop een eigen betekenis: met een komma zou het antwoord ook naar een tweede adres gaan.
_LEESTEKENS = set(',;:<>()[]"\\')


def _formulier(request: Request, *, klaar: bool = False, fout: str | None = None, status_code: int = 200, **velden: str):
    return render(request, "contact.html", status_code=status_code, klaar=klaar, fout=fout, kan_mailen=mail.aan(),
                  adres=ADRES, naam_max=NAAM_MAX, bericht_max=BERICHT_MAX,
                  velden={k: velden.get(k, "") for k in ("naam", "email", "bericht")})


@router.get("/contact")
def pagina(request: Request, stand: str = ""):
    return _formulier(request, klaar=stand == "verstuurd")


@router.post("/contact")
def versturen(request: Request, naam: str = Form(""), email: str = Form(""), bericht: str = Form(""),
              website: str = Form("")):
    klaar = RedirectResponse("/contact?stand=verstuurd", status_code=303)
    if website:  # verborgen veld: alleen bots vullen het in
        return klaar
    naam = " ".join(naam.split())[:NAAM_MAX]
    bericht = bericht.replace("\r\n", "\n").strip()  # de browser telt een regeleinde als één teken
    velden = {"naam": naam, "email": email[:254], "bericht": bericht}
    afzender = _adres(email)
    if afzender is None or _LEESTEKENS & set(afzender):
        return _formulier(request, fout=_("Ongeldig e-mailadres."), status_code=400, **velden)
    if not bericht or len(bericht) > BERICHT_MAX:
        return _formulier(request, fout=_("Schrijf een bericht van hooguit {n} tekens.").format(n=BERICHT_MAX),
                          status_code=400, **velden)
    niet_gelukt = _("Je bericht is niet verstuurd. Probeer het later opnieuw of mail naar {adres}.").format(adres=ADRES)
    if not mail.aan() or not mail.mag_contact():
        return _formulier(request, fout=niet_gelukt, status_code=503, **velden)
    tekst = f"Van: {naam or '(geen naam)'} <{afzender}>\n\n{bericht}\n"
    if not mail.stuur(ADRES, "Contactformulier Synoptikon", tekst, antwoord_aan=afzender):
        return _formulier(request, fout=niet_gelukt, status_code=503, **velden)
    return klaar
