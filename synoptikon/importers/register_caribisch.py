"""Register van wetten van de Caribische staten (#260). Bronnen:

* BS: laws.bahamas.gov.bs (Office of the Attorney General), herziene wetten als pdf; alleen niet-commercieel gebruik,
  met vermelding van bron en auteursrecht (23-12-2026). De grondwet staat niet in de lijst van wetten; de Consumer
  Protection Act, 2023 is een scan zonder tekstlaag.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("BS", afk, "legbs", i, t, systematiek=True) for afk, i, t in [
        ("SGA", "S-1904-0037", "Sale of Goods Act (Ch. 337, Bahamas)"),
        ("LA", "L-1995-0009", "Limitation Act (Ch. 83, Bahamas)"),
        ("CA", "C-1992-0018", "Companies Act (Ch. 308, Bahamas)"),
    ]],
]
