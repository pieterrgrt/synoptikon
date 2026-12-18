"""Register van de Slowaakse kernwetten (Slov-Lex, regio "europa").

Eén regel per wet: stelsel, citeerafkorting (`None` = de hoofdcodificatie
Občiansky zákonník), importer, de ELI-achtige Zbierka-id (`jaar/nummer`) en de titel.
De versies zijn nagekeken via de open-data-API van Slov-Lex op 18-12-2026.
De nieuwe Občiansky zákonník (260/2026 Z. z.) treedt volgens Slov-Lex pas in werking op
1 juli 2027 en blijft daarmee buiten deze kernwetten.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("SK", None, "slovlex", "1964/40", "Občiansky zákonník"),
    Wet("SK", "Ústava SR", "slovlex", "1992/460", "Ústava Slovenskej republiky", systematiek=True),
    Wet("SK", "OBZ", "slovlex", "1991/513", "Obchodný zákonník", systematiek=True),
    Wet("SK", "ZOS", "slovlex", "2024/108", "Zákon o ochrane spotrebiteľa", systematiek=True),
    Wet("SK", "CSP", "slovlex", "2015/160", "Civilný sporový poriadok", systematiek=True),
    Wet("SK", "ZMPSaP", "slovlex", "1963/97", "Zákon o medzinárodnom práve súkromnom a procesnom", systematiek=True),
]
