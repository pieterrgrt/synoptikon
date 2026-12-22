"""Register van wetten van Newfoundland en Labrador (#235). Bron: Statutes of Newfoundland and Labrador, House of Assembly
(assembly.nl.ca/legislation/sr/statutes), geconsolideerde tekst; robots.txt laat alles toe behalve /search (22-12-2026).
Id = bestandsnaam zonder `.htm`.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("CA-NL", afk, "assembly_nl", i, t, systematiek=True) for afk, i, t in [
        ("LA", "l16-1", "Limitations Act (SNL1995 c. L-16.1)"),
        ("SGA", "s06", "Sale of Goods Act (RSNL1990 c. S-6)"),
        ("CPBPA", "c31-1", "Consumer Protection and Business Practices Act (SNL2009 c. C-31.1)"),
        ("CA", "c36", "Corporations Act (RSNL1990 c. C-36)"),
    ]],
]
