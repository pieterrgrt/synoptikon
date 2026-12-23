"""Register van wetten van Tonga (#312). Bron: ago.gov.to (Attorney General's Office), Current Revised Edition als pdf;
geen voorwaarden op de site gevonden (23-12-2026). De Consumer Protection Act staat er niet in: naast die van 2000
staat er een van 2025, en welke geldt is niet nagegaan.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("TO", afk, "pacleg", i, t, systematiek=True) for afk, i, t in [
        ("CONST", "TO-C-1988-0002", "Constitution of Tonga (Cap. 1.01)"),
        ("CIVL", "TO-C-1966-0012", "Civil Law Act (Cap. 5.01)"),
        ("CA", "TO-C-1995-0014", "Companies Act"),
    ]],
]
