"""Registerregels voor Argentinië (#310). Bron: argentina.gob.ar/normativa (CC BY 4.0), zie `importers/argentina.py`.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("AR", None, "argentina", "ley-26994-235975/actualizacion", "Código Civil y Comercial de la Nación"),
    Wet("AR", "CN", "argentina", "ley-24430-804/texto", "Constitución de la Nación Argentina", systematiek=True),
    Wet("AR", "LDC", "argentina", "ley-24240-638/actualizacion", "Ley de Defensa del Consumidor", systematiek=True),
    Wet("AR", "LGS", "argentina", "ley-19550-25553/actualizacion", "Ley General de Sociedades 19.550", systematiek=True),
    Wet("AR", "CPCCN", "argentina", "ley-17454-16547/actualizacion", "Código Procesal Civil y Comercial de la Nación",
        systematiek=True),
]
