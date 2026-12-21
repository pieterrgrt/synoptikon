"""Register van de Slowaakse kernwetten (Slov-Lex, #181).

De ids en actuele versies zijn op 21-12-2026 gecontroleerd. De consumentenwet is
108/2024; 250/2007 is door die wet vervangen. Het IPR staat in 97/1963.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("SK", None, "slovlex", "SK/ZZ/1964/40", "Občiansky zákonník", systematiek=True),
    Wet("SK", "Ústava", "slovlex", "SK/ZZ/1992/460", "Ústava Slovenskej republiky", systematiek=True),
    Wet("SK", "ObchZ", "slovlex", "SK/ZZ/1991/513", "Obchodný zákonník", systematiek=True),
    Wet("SK", "ZOS", "slovlex", "SK/ZZ/2024/108", "Zákon o ochrane spotrebiteľa", systematiek=True),
    Wet("SK", "CSP", "slovlex", "SK/ZZ/2015/160", "Civilný sporový poriadok", systematiek=True),
    Wet("SK", "ZMPS", "slovlex", "SK/ZZ/1963/97", "Zákon o medzinárodnom práve súkromnom a procesnom", systematiek=True),
]
