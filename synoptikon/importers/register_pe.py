"""Registerregels voor Peru (#316): grondwet en burgerlijk wetboek als officiële uitgave van MINJUS, via `pdfwet`.

Het burgerlijk wetboek is de uitgave van 2014; de doorlopend bijgewerkte databank SPIJ geeft een time-out.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("PE", None, "pdfwet", "pe-civil", "Código Civil (edición de 2014)"),
    Wet("PE", "Const", "pdfwet", "pe-constitucion", "Constitución Política del Perú", systematiek=True),
]
