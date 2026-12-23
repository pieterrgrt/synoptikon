"""Registerregels voor Zimbabwe (#318). Bron: Veritas, zie `importers/pdfsecties.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("ZW", "CoZ", "pdfsecties", "zw-constitution", "Constitution of Zimbabwe", systematiek=True),
]
