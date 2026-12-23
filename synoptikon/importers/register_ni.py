"""Registerregels voor Nicaragua (#316). Bron: de Asamblea Nacional, zie `importers/asamblea_ni.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("NI", None, "asamblea_ni", "ni-civil", "Código Civil de la República de Nicaragua"),
    *[Wet("NI", afk, "asamblea_ni", i, t, systematiek=True) for afk, i, t in [
        ("Cn", "ni-constitucion", "Constitución Política de la República de Nicaragua"),
        ("CPCN", "ni-procesal-civil", "Código Procesal Civil de la República de Nicaragua"),
        ("LPDCU", "ni-consumidor", "Ley de Protección de los Derechos de las Personas Consumidoras y Usuarias"),
    ]],
]
