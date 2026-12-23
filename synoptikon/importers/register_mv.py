"""Registerregels voor de Maldiven (#317). Zie `importers/mv_grondwet.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("MV", "Const", "mv_grondwet", "constitution", "Constitution of the Republic of Maldives (2008)", systematiek=True)]
