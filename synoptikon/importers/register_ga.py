"""Registerregels voor Gabon (#311). Bron: het Journal officiel, zie `importers/jo_ga.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("GA", None, "jo_ga", "constitution", "Constitution de la République Gabonaise (2024)", systematiek=True),
]
