"""Mail van Synoptikon versturen, via de SMTP-instellingen in `.env` (SYNOPTIKON_SMTP_*).

Drie gebruikers: het contactformulier (routes/contact.py), de bevestiging na aanmelden op de wachtlijst
(routes/wachtlijst.py, op de achtergrond) en het openingsbericht (`synoptikon wachtlijst --doen`, cli.py). Zonder host of afzender staat mail uit; dan gebeurt er niets.
"""
from __future__ import annotations

import logging
import smtplib
import threading
import time
from contextlib import contextmanager
from email.message import EmailMessage
from email.utils import make_msgid

from ..config import settings

log = logging.getLogger(__name__)

# Bevestigingen per uur, over alle adressen samen: het formulier is open, dus een bot zou er anders vreemden
# mee kunnen bestoken. De opening (cli) telt niet mee.
PER_UUR = 30
# Berichten via het contactformulier hebben een eigen maximum, zodat ze de bevestigingen niet verdringen.
CONTACT_PER_UUR = 20
_verstuurd: list[float] = []
_contact: list[float] = []
_slot = threading.Lock()


def aan() -> bool:
    return bool(settings.smtp_host and settings.smtp_van)


@contextmanager
def verbinding():
    """Eén SMTP-verbinding: SSL op poort 465, anders STARTTLS; inloggen als er een gebruiker is."""
    klasse = smtplib.SMTP_SSL if settings.smtp_port == 465 else smtplib.SMTP
    with klasse(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
        if klasse is smtplib.SMTP:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password or "")
        yield smtp


def bericht(aan_adres: str, onderwerp: str, tekst: str, antwoord_aan: str | None = None,
            html: str | None = None) -> EmailMessage:
    """Platte tekst, met `html` erbij als opgemaakte versie; een mailprogramma kiest zelf."""
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = settings.smtp_van, aan_adres, onderwerp
    if antwoord_aan:
        m["Reply-To"] = antwoord_aan
    m["Message-ID"] = make_msgid(domain=(settings.smtp_van or "synoptikon").rpartition("@")[2] or None)
    m.set_content(tekst)
    if html:
        m.add_alternative(html, subtype="html")
    return m


def _telt_mee(lijst: list[float], maximum: int) -> bool:
    nu = time.monotonic()
    with _slot:
        lijst[:] = [t for t in lijst if nu - t < 3600]
        if len(lijst) >= maximum:
            return False
        lijst.append(nu)
        return True


def mag_nog() -> bool:
    """Telt één bevestiging mee als het binnen het uurmaximum past."""
    return _telt_mee(_verstuurd, PER_UUR)


def mag_contact() -> bool:
    """Telt één bericht van het contactformulier mee als het binnen het uurmaximum past."""
    return _telt_mee(_contact, CONTACT_PER_UUR)


def stuur(aan_adres: str, onderwerp: str, tekst: str, antwoord_aan: str | None = None, html: str | None = None) -> bool:
    """Eén bericht; fouten worden gelogd en geven False."""
    if not aan():
        return False
    try:
        with verbinding() as smtp:
            smtp.send_message(bericht(aan_adres, onderwerp, tekst, antwoord_aan, html))
        return True
    except (smtplib.SMTPException, OSError) as e:
        log.warning("mail aan %s niet verstuurd: %s", aan_adres, e)
        return False
