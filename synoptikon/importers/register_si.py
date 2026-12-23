"""Registerregels voor Slovenië (#316). Bron: PISRS, zie `importers/pisrs.py`. De ZMZPP ontbreekt nog."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("SI", None, "pisrs", "ZAKO1263", "Obligacijski zakonik"),
    *[Wet("SI", afk, "pisrs", i, t, systematiek=True) for afk, i, t in [
        ("Ustava", "USTA1", "Ustava Republike Slovenije"),
        ("ZGD-1", "ZAKO4291", "Zakon o gospodarskih družbah"),
        ("ZVPot", "ZAKO7054", "Zakon o varstvu potrošnikov"),
        ("ZPP", "ZAKO1212", "Zakon o pravdnem postopku"),
    ]],
]
