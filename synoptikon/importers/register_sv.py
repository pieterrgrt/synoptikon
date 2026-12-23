"""Registerregels voor El Salvador (#316). Bron: de Asamblea Legislativa (asamblea.gob.sv), via `pdfwet`.

Alleen de grondwet: de wetboeken staan daar niet als geconsolideerde tekst op een vaste plek.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("SV", "Cn", "pdfwet", "sv-constitucion", "Constitución de la República de El Salvador")]
