"""Registerregels voor Macau (#62). Bron: Boletim Oficial, zie `importers/macau.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("MO", "CCM", "macau", "99/31/codcivpt/codciv0001", "Código Civil (Macau)", systematiek=True)]
