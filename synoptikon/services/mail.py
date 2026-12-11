"""Mail van Synoptikon versturen, via de SMTP-instellingen in `.env` (SYNOPTIKON_SMTP_*).

Twee gebruikers: de bevestiging na aanmelden op de wachtlijst (routes/wachtlijst.py, op de achtergrond) en het
openingsbericht (`synoptikon wachtlijst --doen`, cli.py). Zonder host of afzender staat mail uit; dan gebeurt er niets.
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
_verstuurd: list[float] = []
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


def bericht(aan_adres: str, onderwerp: str, tekst: str) -> EmailMessage:
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = settings.smtp_van, aan_adres, onderwerp
    m["Message-ID"] = make_msgid(domain=(settings.smtp_van or "synoptikon").rpartition("@")[2] or None)
    m.set_content(tekst)
    return m


def mag_nog() -> bool:
    """Telt één bevestiging mee als het binnen het uurmaximum past."""
    nu = time.monotonic()
    with _slot:
        _verstuurd[:] = [t for t in _verstuurd if nu - t < 3600]
        if len(_verstuurd) >= PER_UUR:
            return False
        _verstuurd.append(nu)
        return True


def stuur(aan_adres: str, onderwerp: str, tekst: str) -> bool:
    """Eén bericht; fouten worden gelogd, niet doorgegeven (dit draait na het antwoord aan de bezoeker)."""
    if not aan():
        return False
    try:
        with verbinding() as smtp:
            smtp.send_message(bericht(aan_adres, onderwerp, tekst))
        return True
    except (smtplib.SMTPException, OSError) as e:
        log.warning("mail aan %s niet verstuurd: %s", aan_adres, e)
        return False
