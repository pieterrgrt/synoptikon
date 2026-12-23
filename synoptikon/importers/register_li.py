"""Register van de Liechtensteinse kernwetten (Lilex, gesetze.li, regio "europa").

Eén regel per wet: stelsel, citeerafkorting (`None` = het ABGB), importer, de LGBl-nummering
zoals in de URL `https://www.gesetze.li/konso/{LGBl-Nr}`, titel en of de systematiekboom uit
de import mag worden aangevuld. De LGBl-nummers zijn nagekeken op 18-12-2026.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("LI", None, "lilex", "1003.001", "Allgemeines bürgerliches Gesetzbuch (ABGB)"),
    Wet("LI", "LV", "lilex", "1921.015", "Verfassung des Fürstentums Liechtenstein", systematiek=True),
    Wet("LI", "PGR", "lilex", "1926.004", "Personen- und Gesellschaftsrecht (PGR)", systematiek=True),
    Wet("LI", "SR", "lilex", "1923.004", "Sachenrecht (SR)", systematiek=True),
    Wet("LI", "EheG", "lilex", "1974.020", "Ehegesetz (EheG)", systematiek=True),
    Wet("LI", "ZPO", "lilex", "1912.009.001", "Zivilprozessordnung (ZPO)", systematiek=True),
    Wet("LI", "EO", "lilex", "1972.032.002", "Exekutionsordnung (EO)", systematiek=True),
    Wet("LI", "IPRG", "lilex", "1996.194", "Gesetz über das internationale Privatrecht (IPRG)", systematiek=True),
    Wet("LI", "KKG", "lilex", "2012.001", "Konsumkreditgesetz (KKG)", systematiek=True),
    Wet("LI", "PHG", "lilex", "1993.012", "Gesetz über die Produktehaftpflicht", systematiek=True),
    Wet("LI", "UWG", "lilex", "1992.121", "Gesetz gegen den unlauteren Wettbewerb (UWG)", systematiek=True),
    Wet("LI", "URG", "lilex", "1999.160", "Urheberrechtsgesetz (URG)", systematiek=True),
    Wet("LI", "MSchG", "lilex", "1997.060", "Markenschutzgesetz (MSchG)", systematiek=True),
    Wet("LI", "DesG", "lilex", "2002.134", "Designgesetz (DesG)", systematiek=True),
]
