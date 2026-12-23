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
    Wet("ES-CT", None, "boe", "BOE-A-2003-2410", "Código Civil de Cataluña · Libro primero (Ley 29/2002)", systematiek=True),
    Wet("ES-CT", None, "boe", "BOE-A-2010-13312", "Código Civil de Cataluña · Libro segundo (Ley 25/2010)", systematiek=True),
    Wet("ES-CT", None, "boe", "BOE-A-2008-9293", "Código Civil de Cataluña · Libro tercero (Ley 4/2008)", systematiek=True),
    Wet("ES-CT", None, "boe", "BOE-A-2008-13533", "Código Civil de Cataluña · Libro cuarto (Ley 10/2008)", systematiek=True),
    Wet("ES-CT", None, "boe", "BOE-A-2006-11130", "Código Civil de Cataluña · Libro quinto (Ley 5/2006)", systematiek=True),
    Wet("ES-CT", None, "boe", "BOE-A-2017-2466", "Código Civil de Cataluña · Libro sexto (Ley 3/2017)", systematiek=True),
    Wet("ES-CT", "CConsum", "boe", "BOE-A-2010-13115", "Código de consumo de Cataluña (Ley 22/2010)", systematiek=True),
    Wet("ES-CT", "LACC", "boe", "BOE-A-2012-3824", "Ley 4/2012, de 5 de marzo, del recurso de casación en materia de derecho civil de Cataluña",
        systematiek=True),
    # ES-AR: Código del Derecho Foral de Aragón, consumentenrecht en forale cassatie
    Wet("ES-AR", None, "boe", "BOA-d-2011-90007", "Código del Derecho Foral de Aragón", systematiek=True),
    Wet("ES-AR", "Ley 16/2006", "boe", "BOE-A-2007-3601",
        "Ley 16/2006, de 28 de diciembre, de Protección y Defensa de los Consumidores y Usuarios de Aragón", systematiek=True),
    Wet("ES-AR", "Ley 4/2005", "boe", "BOE-A-2005-14405", "Ley 4/2005, de 14 de junio, sobre la casación foral aragonesa",
        systematiek=True),
    # ES-NC: de Navarraanse Compilación (Fuero Nuevo) en het consumentenestatuut
    Wet("ES-NC", None, "boe", "BOE-A-1973-330", "Compilación del Derecho Civil Foral de Navarra (Fuero Nuevo)", systematiek=True),
    Wet("ES-NC", "Ley Foral 34/2022", "boe", "BOE-A-2023-470",
        "Ley Foral 34/2022, de 12 de diciembre, reguladora del Estatuto de las personas consumidoras y usuarias", systematiek=True),
    # ES-PV: Baskisch burgerlijk recht, consumentenestatuut en Baskische cassatie
    Wet("ES-PV", None, "boe", "BOE-A-2015-8273", "Ley 5/2015, de 25 de junio, de Derecho Civil Vasco", systematiek=True),
    Wet("ES-PV", "Ley 4/2023", "boe", "BOE-A-2023-13537",
        "Ley 4/2023, de 27 de abril, del Estatuto de las personas consumidoras y usuarias", systematiek=True),
    Wet("ES-PV", "Ley 4/2022", "boe", "BOE-A-2022-9851", "Ley 4/2022, de 19 de mayo, del Recurso de Casación Civil Vasco",
        systematiek=True),
    # ES-GA: Galicisch burgerlijk recht, consumentenwet en cassatie
    Wet("ES-GA", None, "boe", "BOE-A-2006-14563", "Ley 2/2006, de 14 de junio, de derecho civil de Galicia", systematiek=True),
    Wet("ES-GA", "Ley 2/2012", "boe", "BOE-A-2012-5595",
        "Ley 2/2012, de 28 de marzo, gallega de protección general de las personas consumidoras y usuarias", systematiek=True),
    Wet("ES-GA", "Ley 5/2005", "boe", "BOE-A-2005-9401",
        "Ley 5/2005, de 25 de abril, reguladora del recurso de casación en materia de derecho civil de Galicia", systematiek=True),
    # ES-IB: de Balearencompilatie, paccionada opvolging en consumentenbescherming
    Wet("ES-IB", None, "boe", "BOIB-i-1990-90001", "Compilación del Derecho Civil de las Illes Balears (Decreto Legislativo 79/1990)",
        systematiek=True),
    Wet("ES-IB", "Ley 8/2022", "boe", "BOE-A-2022-20278",
        "Ley 8/2022, de 11 de noviembre, de sucesión voluntaria paccionada o contractual de las Illes Balears", systematiek=True),
    Wet("ES-IB", "Ley 7/2014", "boe", "BOE-A-2014-8820",
        "Ley 7/2014, de 23 de julio, de protección de las personas consumidoras y usuarias de las Illes Balears", systematiek=True),
]
