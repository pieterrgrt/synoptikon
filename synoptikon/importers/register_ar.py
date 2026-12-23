"""Registerregels voor Argentinië (#310). Bron: argentina.gob.ar/normativa (CC BY 4.0), zie `importers/argentina.py`.

Vennootschapsrecht (Ley 19.550) en procesrecht staan er nog niet in: hun adressen zijn nog niet gevonden.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("AR", None, "argentina", "ley-26994-235975/actualizacion", "Código Civil y Comercial de la Nación"),
    Wet("AR", "CN", "argentina", "ley-24430-804/texto", "Constitución de la Nación Argentina", systematiek=True),
    Wet("AR", "LDC", "argentina", "ley-24240-638/actualizacion", "Ley de Defensa del Consumidor", systematiek=True),
]
