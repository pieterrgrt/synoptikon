"""Een cache die nooit laat wachten: een verlopen waarde komt meteen terug en wordt op de achtergrond ververst.

Tellen over bijna 60.000 wetten kost op een drukke server tientallen seconden (voorpagina, `/stelsels`). Alleen de
allereerste aanvraag, nog zonder waarde, rekent zelf. De cache staat per `verborgen.nu()`: de beheerder ziet andere
stelsels dan de rest, en de achtergrondthread rekent met dezelfde verborgen stelsels (`verborgen.mee`)."""
from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from .. import verborgen

TIJD = 600      # seconden dat een waarde vers heet; ook dat er tussen twee verversingen minstens zit
HERHAAL = 60    # na een mislukte verversing: zo lang wachten voor een nieuwe poging

_slot = threading.Lock()


def vers(cache: dict, db: Session, bereken: Callable[[Session], Any], vernieuw: bool = False) -> Any:
    """De waarde uit `cache` voor de verborgen stelsels van nu. `bereken(db)` rekent hem uit. Is hij ouder dan `TIJD`,
    dan komt hij toch terug en start hooguit één verversing per cache en per set verborgen stelsels. `vernieuw`
    rekent meteen opnieuw, op de aanvragende thread."""
    staat = cache.setdefault(verborgen.nu(), {})
    if not vernieuw and "waarde" in staat:
        if time.monotonic() - staat["tijd"] >= TIJD:
            _ververs_later(staat, bereken)
        return staat["waarde"]
    waarde = bereken(db)
    staat.update(tijd=time.monotonic(), waarde=waarde)
    return waarde


def _ververs_later(staat: dict, bereken: Callable[[Session], Any]) -> None:
    with _slot:
        if staat.get("bezig"):
            return
        staat["bezig"] = True

    def werk() -> None:
        from ..db import session_factory

        try:
            with session_factory()() as db:
                waarde = bereken(db)
            staat.update(tijd=time.monotonic(), waarde=waarde)
        except Exception:  # de oude waarde blijft staan; over een minuut opnieuw proberen
            staat["tijd"] = time.monotonic() - TIJD + HERHAAL
        finally:
            staat["bezig"] = False

    threading.Thread(target=verborgen.mee(werk), daemon=True).start()
