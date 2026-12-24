"""Een vraag met haar vergelijking delen via een link die zonder account te openen is (/delen/<deelcode>).

Naar het patroon van `delen.py` (leerlijsten): privé is de standaard, de code is onraadbaar, en intrekken wist de code, zodat
de link meteen dood is. Het verschil is dat de ontvanger geen account heeft; daarom is wat de pagina toont streng afgebakend:

* de vraag (titel, omschrijving, rechtsgebied), de stelsels met hun antwoord in één zin (`Antwoord.kern`) en de bronnen
  eronder met bronvermelding;
* de tekst van een bron alleen als de licentie van zijn bron openbaar tonen toestaat (`gegevensbronnen`: hergebruik `open`);
  anders staat er de citeertitel met een link naar de bron;
* nooit: notities (`Notitie`, `AntwoordBron.notitie`), markeringen, de uitgebreide analyse, de naam van de maker, begrippen.

Alles staat achter `settings.delen_vergelijking`, standaard uit."""
from __future__ import annotations

import secrets
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..models import Antwoord, AntwoordBron, Bron, Vraag, now
from . import gegevensbronnen

LIMIET = 60       # verzoeken per minuut per adres
VENSTER = 60.0


@dataclass
class GedeeldeBron:
    bron: Bron
    rol: str | None
    tekst: str | None          # alleen als de licentie het toelaat
    link: str | None           # anders (en ook naast de tekst): de bron zelf


@dataclass
class GedeeldAntwoord:
    antwoord: Antwoord
    bronnen: list[GedeeldeBron] = field(default_factory=list)


def aan() -> bool:
    return settings.delen_vergelijking


def deel(vraag: Vraag) -> str:
    """Zet het delen aan (of laat het aan staan) → de code. Een bestaande code blijft dezelfde."""
    if not vraag.deelcode:
        vraag.deelcode = secrets.token_urlsafe(12)
        vraag.gedeeld_op = now()
    return vraag.deelcode


def trek_in(vraag: Vraag) -> None:
    """De link is meteen dood; opnieuw delen geeft een nieuwe code."""
    vraag.deelcode = None
    vraag.gedeeld_op = None


def zoek(db: Session, code: str) -> Vraag | None:
    if not aan() or not code or len(code) > 24:
        return None
    return db.scalar(select(Vraag).where(Vraag.deelcode == code).options(
        selectinload(Vraag.antwoorden).selectinload(Antwoord.bronnen).selectinload(AntwoordBron.bron),
        selectinload(Vraag.antwoorden).selectinload(Antwoord.stelsel)))


def mag_tonen(bron: Bron) -> bool:
    """Staat de licentie van de bron toe dat zijn tekst openbaar wordt getoond? Onbekende bronnen niet."""
    b = gegevensbronnen.van(bron.url)
    return b is not None and b.hergebruik == "open"


def inhoud(vraag: Vraag) -> list[GedeeldAntwoord]:
    """Per stelsel met een antwoord of bronnen wat de openbare pagina toont."""
    uit = []
    for a in vraag.antwoorden:
        if not (a.kern or a.bronnen):
            continue
        g = GedeeldAntwoord(a)
        for ab in a.bronnen:
            b = ab.bron
            toon = bool(b.tekst) and mag_tonen(b)
            link = b.url if b.url and b.url.startswith(("https://", "http://")) else None
            g.bronnen.append(GedeeldeBron(b, ab.rol, b.tekst if toon else None, link))
        uit.append(g)
    return uit


class Verzoeken:
    """Een schuivend venster per adres: te veel verzoeken geven 429. Alleen in het geheugen (één worker)."""

    def __init__(self, limiet: int = LIMIET, venster: float = VENSTER) -> None:
        self.limiet, self.venster = limiet, venster
        self._per: dict[str, deque[float]] = defaultdict(deque)

    def toegestaan(self, adres: str) -> bool:
        t = time.monotonic()
        rij = self._per[adres]
        while rij and rij[0] <= t - self.venster:
            rij.popleft()
        if len(rij) >= self.limiet:
            return False
        rij.append(t)
        if len(self._per) > 5000:  # verlopen adressen opruimen
            for k in [k for k, r in self._per.items() if not r or r[-1] <= t - self.venster]:
                del self._per[k]
        return True


verzoeken = Verzoeken()
