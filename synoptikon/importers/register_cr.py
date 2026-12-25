"""Registerregels voor Costa Rica (#253). Bron: SINALEVI (sinalevi.go.cr), geldende tekst per norm.

robots.txt bestaat niet (404, 22-12-2026). De Constitución Política (norm 871) en het Código Civil (norm 15437) zijn
gecontroleerd op 22-12-2026; de overige zeven op 25-12-2026 (#470), elk aan titel en nummering herkend.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("CR", "CPCR", "sinalevi", "871", "Constitución Política de la República de Costa Rica", systematiek=True),
    Wet("CR", "CCCR", "sinalevi", "15437", "Código Civil de Costa Rica", systematiek=True),
    *[Wet("CR", afk, "sinalevi", i, t, systematiek=True) for afk, i, t in [
        ("CComCR", "6239", "Código de Comercio (Ley 3284)"),
        ("LPCDCCR", "26481", "Ley de Promoción de la Competencia y Defensa Efectiva del Consumidor (Ley 7472)"),
        ("LPDCR", "70975", "Ley de Protección de la Persona frente al tratamiento de sus datos personales (Ley 8968)"),
        ("CTCR", "8045", "Código de Trabajo (Ley 2)"),
        ("CPCCR", "81360", "Código Procesal Civil (Ley 9342)"),
        ("CFCR", "970", "Código de Familia (Ley 5476)"),
        ("CPenCR", "5027", "Código Penal (Ley 4573)"),
    ]],
]
