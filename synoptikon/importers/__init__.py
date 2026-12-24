"""Importers voor wetteksten.

Elke importer levert een `Geparseerd`-object (titel, versie, artikelen) uit
een ruwe download of een lokaal bestand. `store.sla_op` schrijft het ruwe
bestand onder data/wetteksten en zet de artikelen in de database. De app
leest daarna uitsluitend uit de database.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Artikel:
    nummer: str
    tekst: str
    opschrift: str | None = None
    pad: str | None = None


@dataclass
class Geparseerd:
    wet_id: str
    titel: str
    versie: str
    bron_url: str | None
    artikelen: list[Artikel] = field(default_factory=list)
    ruw: bytes | None = None
    ruw_extensie: str = "xml"
    afkorting: str | None = None  # citeerafkorting volgens de bron (DE: amtabk/jurabk)
    stijl: str | None = None  # "Art" als de wet artikelen heeft in plaats van paragrafen (GG, EGBGB)
    verdragnummer: str | None = None  # BWBV-verdragen: nummer in de Verdragenbank (005132)
    voorbehoud: str | None = None  # vermelding die de bron bij de tekst eist, letterlijk (Maine)


class BronVol(Exception):
    """De bron laat vandaag geen verzoeken meer toe (daglimiet). Dit zegt niets over de wet die aan de beurt was."""


class ImportOvergeslagen(Exception):
    """De importer kan niet draaien (bijv. geen API-sleutel) en slaat netjes over."""
