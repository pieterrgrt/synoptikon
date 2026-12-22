"""Registerregels voor de Filipijnen (#247). Bron: The Lawphil Project (lawphil.net), HTML per wet.

Paden nagekeken op 22-12-2026: Civil Code (RA 386), Revised Penal Code (Act 3815), Revised Corporation Code (RA 11232)
en de Grondwet van 1987. Licentie CC BY-NC 4.0: alleen niet-commercieel gebruik, met naamsvermelding.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("PH", None, "lawphil", "statutes/repacts/ra1949/ra_386_1949.html", "Civil Code of the Philippines (Republic Act No. 386)", systematiek=True),
    Wet("PH", "Const", "lawphil", "consti/cons1987.html", "1987 Constitution of the Republic of the Philippines", systematiek=True),
    Wet("PH", "RPC", "lawphil", "statutes/acts/act1930/act_3815_1930.html", "The Revised Penal Code (Act No. 3815)", systematiek=True),
    Wet("PH", "RCC", "lawphil", "statutes/repacts/ra2019/ra_11232_2019.html", "Revised Corporation Code (Republic Act No. 11232)", systematiek=True),
]
