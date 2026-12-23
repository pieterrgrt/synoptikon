"""Registerregels voor Mexico (#316): de federale wetten. Bron: Orden Jurídico Nacional, zie `ordenjuridico.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("MX", None, "ordenjuridico", "wo17186", "Código Civil Federal"),
    *[Wet("MX", afk, "ordenjuridico", i, t, systematiek=True) for afk, i, t in [
        ("CPEUM", "wo14166", "Constitución Política de los Estados Unidos Mexicanos"),
        ("CCom", "wo38904", "Código de Comercio"),
        ("LGSM", "wo41", "Ley General de Sociedades Mercantiles"),
        ("LFPC", "wo120869", "Ley Federal de Protección al Consumidor"),
        ("CNPCF", "wo125098", "Código Nacional de Procedimientos Civiles y Familiares"),
    ]],
]
