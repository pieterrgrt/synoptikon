"""Registerregels voor Fiji (#317). Bron: Laws of Fiji (laws.gov.fj), zie `importers/legfiji.py`.

Fiji heeft geen burgerlijk wetboek; het privaatrecht is common law met losse wetten. De id's zijn de `ActId`'s uit
``/api/get_all_acts`` (nagekeken 23-12-2026).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("FJ", afk, "legfiji", i, t, systematiek=True) for afk, i, t in [
        ("CFJ", "constitution", "Constitution of the Republic of Fiji"),
        ("SGA", "2707", "Sale of Goods Act 1979"),
        ("CCA", "2960", "Consumer Credit Act 1999"),
        ("FCCCA", "2733", "Fijian Competition and Consumer Commission Act 2010"),
        ("PLA", "2583", "Property Law Act 1971"),
        ("LA", "833", "Limitation Act 1971"),
        ("CA", "10276", "Companies Act 2015"),
    ]],
]
