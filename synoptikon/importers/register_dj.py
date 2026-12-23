"""Registerregels voor Djibouti (#318). Bron: Journal officiel, zie `importers/jodj.py`; de id's zijn die van de API."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("DJ", afk, "jodj", i, t, systematiek=True) for afk, i, t in [
        ("CTD", "58831", "Code du travail (Loi n° 133/AN/05)"),
        ("CFD", "59672", "Code de la famille (Loi n° 152/AN/02)"),
        ("LCC", "60350", "Loi n° 28/AN/08 sur la concurrence et la protection du consommateur"),
    ]],
]
