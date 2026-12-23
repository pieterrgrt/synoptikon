"""Registerregels voor Costa Rica (#253). Bron: SINALEVI (sinalevi.go.cr), geldende tekst per norm.

robots.txt bestaat niet (404, 22-12-2026). De Constitución Política (norm 871) en het Código Civil (norm 15437) zijn
gecontroleerd; Código de Comercio (Ley 3284) en Ley 7472 (consumentenwet) niet: de zoekfunctie geeft HTTP 500 en de norm-id's
zijn niet te raden.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("CR", "CPCR", "sinalevi", "871", "Constitución Política de la República de Costa Rica", systematiek=True),
    Wet("CR", "CCCR", "sinalevi", "15437", "Código Civil de Costa Rica", systematiek=True),
]
