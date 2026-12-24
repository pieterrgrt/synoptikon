"""Weergave van partijen bij een verdrag (tabel `Partij`).

De stelsels van het profiel staan bovenaan de tabel, in de volgorde van het profiel; de overige staten volgen
alfabetisch op hun Nederlandse naam uit `bronnen_wereld`.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from ..importers import bronnen_wereld
from ..models import Partij


@dataclass(frozen=True)
class Regel:
    code: str
    naam: str
    ondertekend: date | None
    in_werking: date | None
    tekst: str | None = None  # voorbehouden, verklaringen en bezwaren, in de taal van de bron
    voorbehoud: bool = False  # de bron meldt er een, maar de tekst is niet gelezen
    bron_url: str | None = None
    geratificeerd: date | None = None  # ratificatie, toetreding of andere slotakte


def naam(code: str) -> str:
    """Nederlandse naam van een stelsel of staat, anders de code zelf."""
    bron = bronnen_wereld.per_code().get(code)
    return bron.naam if bron is not None else code


def regels(partijen: Iterable[Partij], mijn: list[str] | None = None) -> list[Regel]:
    """De partijen als regels voor de verdragspagina: de stelsels van het profiel eerst, daarna alfabetisch."""
    volgorde = {code: i for i, code in enumerate(mijn or [])}
    # Alleen de volledige tekst van de Verdragenbank heeft regeleinden (datum, dan tekst); de HCCH geeft korte codes.
    uit = [Regel(p.stelsel_code, naam(p.stelsel_code), p.ondertekend, p.in_werking,
                 tekst=p.voorbehouden if "\n" in (p.voorbehouden or "") else None,
                 voorbehoud=p.voorbehouden == "voorbehoud", bron_url=p.bron_url,
                 geratificeerd=p.geratificeerd) for p in partijen]
    return sorted(uit, key=lambda r: (0, volgorde[r.code]) if r.code in volgorde else (1, r.naam))
