"""Registerregels voor Bolivia (#311). Bron: LexiVox (tweede bron), zie `importers/lexivox.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("BO", None, "lexivox", "BO-COD-DL12760B", "Código Civil", systematiek=True),
    Wet("BO", 'CPE', "lexivox", "BO-CPE-20090207", "Constitución Política del Estado", systematiek=True),
    Wet("BO", 'CCom', "lexivox", "BO-COD-DL14379", "Código de Comercio", systematiek=True),
    Wet("BO", 'CPC', "lexivox", "BO-L-N439", "Código Procesal Civil (Ley 439)", systematiek=True),
    Wet("BO", 'LDC', "lexivox", "BO-L-N453", "Ley General de los Derechos de las Usuarias y los Usuarios y de las Consumidoras y los Consumidores (Ley 453)", systematiek=True),
]
