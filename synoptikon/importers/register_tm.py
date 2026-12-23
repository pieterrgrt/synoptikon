"""Registerregels voor Turkmenistan (#317). Bron: de Mejlis, zie `importers/mejlis.py`; de id's zijn die van ``/single-code/<id>``."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("TM", afk, "mejlis", i, t, systematiek=True) for afk, i, t in [
        ("ГК ТМ", "6", "Гражданский кодекс Туркменистана"),
        ("ГПК ТМ", "23", "Гражданский процессуальный кодекс Туркменистана"),
        ("ТК ТМ", "12", "Трудовой кодекс Туркменистана"),
        ("СК ТМ", "16", "Семейный кодекс Туркменистана"),
    ]],
]
