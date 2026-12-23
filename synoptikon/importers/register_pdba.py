"""Registerregels voor grondwetten uit de Political Database of the Americas (#319); zie `pdba.py`."""
from __future__ import annotations

from .pdba import GRONDWETTEN, STATEN
from .register import Wet

WETTEN: list[Wet] = [
    Wet(code, afk, "pdba", wet_id, GRONDWETTEN[wet_id][0], systematiek=True) for code, afk, wet_id in STATEN
]
