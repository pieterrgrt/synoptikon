"""Registerregels voor Monaco (#62). Bron: LégiMonaco, zie `importers/legimonaco.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("MC", "CCMC", "legimonaco", "code-civil", "Code civil (Monaco)", systematiek=True)]
