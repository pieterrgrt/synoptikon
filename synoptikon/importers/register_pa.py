"""Registerregels voor Panama (#316): alleen de grondwet, via `pdfwet`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("PA", "Cn", "pdfwet", "pa-constitucion", "Constitución Política de la República de Panamá")]
