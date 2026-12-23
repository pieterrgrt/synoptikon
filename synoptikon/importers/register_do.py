"""Registerregels voor República Dominicana (#316): alleen de grondwet, via `pdfwet`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("DO", "Cn", "pdfwet", "do-constitucion", "Constitución de la República Dominicana")]
