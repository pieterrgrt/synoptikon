"""Registerregels voor Egypte (#203). Bron: Manshurat Qanuniya (tweede bron), zie `manshurat.py`.

Alleen de grondwet: de Code civil en de andere wetboeken staan er als scan zonder tekstlaag.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("EG", "CstEG", "manshurat", "14675", "دستور جمهورية مصر العربية", systematiek=True)]
