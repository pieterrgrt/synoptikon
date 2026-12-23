"""Register van wetten van de Marshalleilanden (#312). Bron: rmiparliament.org, grondwet en herziene wetten (MIRC) als
pdf; geen licentie of voorwaarden gevonden, de site vermeldt `All Rights Reserved` (23-12-2026).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("MH", afk, "rmiparliament", i, t, systematiek=True) for afk, i, t in [
        ("CONST", "1979-0000", "Constitution of the Republic of the Marshall Islands"),
        ("BCA", "1990-0091", "Business Corporations Act (52 MIRC Ch. 1)"),
        ("CPA", "1970-0032", "Consumer Protection Act (20 MIRC Ch. 4)"),
        ("CPROC", "1966-2901", "Civil Procedure Act (29 MIRC Ch. 1)"),
    ]],
]
