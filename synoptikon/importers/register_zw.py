"""Registerregels voor Zimbabwe (#318, #470). Bron: Veritas, zie `importers/pdfsecties.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("ZW", "CoZ", "pdfsecties", "zw-constitution", "Constitution of Zimbabwe", systematiek=True),
    *[Wet("ZW", afk, "pdfsecties", i, t, systematiek=True) for afk, i, t in [
        ("COBEA", "zw-companies", "Companies and Other Business Entities Act [Chapter 24:31]"),
        ("CPAZW", "zw-consumer", "Consumer Protection Act [Chapter 14:44]"),
        ("CDPAZW", "zw-data", "Cyber and Data Protection Act [Chapter 12:07]"),
        ("LAZW", "zw-labour", "Labour Act [Chapter 28:01]"),
        ("MAZW", "zw-marriages", "Marriages Act, 2022 (Zimbabwe)"),
        ("DRAZW", "zw-deeds", "Deeds Registries Act [Chapter 20:05]"),
        ("CLCRA", "zw-criminal", "Criminal Law (Codification and Reform) Act [Chapter 9:23]"),
    ]],
]
