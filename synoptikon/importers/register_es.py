"""ES: de Catalaanse en forale wetten (deelstaten van Spanje) via de BOE-importer.

De BOE `legislación consolidada` bevat naast de staatswetten ook de wetten van de
autonome gemeenschappen, met hun eigen id (`BOE-A-…`, `BOA-d-…`, `BOIB-i-…`).
Per deelstaat staan hier de kernwetten: het burgerlijk wetboek (van Catalonië de
zes boeken, elk een eigen wet), het consumentenrecht en, waar de deelstaat een
eigen regeling heeft, de burgerlijke cassatie. Handels- en vennootschapsrecht,
burgerlijk procesrecht en internationaal privaatrecht zijn Spaans staatsrecht
(zie ES); de Catalaanse en forale wetten vullen het Código Civil aan.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    # ES-CT: het Codi civil de Catalunya, boek voor boek, en het Codi de consum
    Wet("ES-CT", None, "boe", "BOE-A-2003-2410", "Código Civil de Cataluña · Libro primero (Ley 29/2002)"),
    Wet("ES-CT", None, "boe", "BOE-A-2010-13312", "Código Civil de Cataluña · Libro segundo (Ley 25/2010)"),
    Wet("ES-CT", None, "boe", "BOE-A-2008-9293", "Código Civil de Cataluña · Libro tercero (Ley 4/2008)"),
    Wet("ES-CT", None, "boe", "BOE-A-2008-13533", "Código Civil de Cataluña · Libro cuarto (Ley 10/2008)"),
    Wet("ES-CT", None, "boe", "BOE-A-2006-11130", "Código Civil de Cataluña · Libro quinto (Ley 5/2006)"),
    Wet("ES-CT", None, "boe", "BOE-A-2017-2466", "Código Civil de Cataluña · Libro sexto (Ley 3/2017)"),
    Wet("ES-CT", "CConsum", "boe", "BOE-A-2010-13115", "Código de consumo de Cataluña (Ley 22/2010)", systematiek=True),
    Wet("ES-CT", "LACC", "boe", "BOE-A-2012-3824", "Ley 4/2012, de 5 de marzo, del recurso de casación en materia de derecho civil de Cataluña",
        systematiek=True),
]
