"""Registerregels voor Nauru (#317). Bron: Laws of Naoero via RonLaw, zie `importers/ronlaw.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("NR", afk, "ronlaw", t, t, systematiek=True) for afk, t in [
        ("CNR", "Constitution of Naoero 1968"),
        ("IA", "Interpretation Act 2011"),
        ("CA", "Corporations Act 1972"),
        ("CPA", "Consumer Protection Act 2024"),
        ("BNRA", "Business Names Registration Act 2018"),
        ("SPAA", "Succession, Probate and Administration Act 1976"),
        ("LA", "Limitation Act 2017"),
    ]],
]
