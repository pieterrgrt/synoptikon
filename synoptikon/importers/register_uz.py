"""Registerregels voor Oezbekistan (#226). Bron: lex.uz, de Konstitutsiya (2023) als HTML.

robots.txt (22-12-2026) geeft een 302 naar een 404-pagina: geen beperkingen opgegeven. Alleen de grondwet is als
kernwet opgenomen; burgerlijk wetboek en andere codes volgen in een eigen opdracht.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("UZ", "KUZ", "lex_uz", "6445145", "Ўзбекистон Республикаси Конституцияси", systematiek=True),
]
