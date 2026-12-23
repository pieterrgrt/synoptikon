"""Registerregels voor Rwanda (#317). Zie `importers/amategeko.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("RW", afk, "amategeko", i, t, systematiek=True) for afk, i, t in [
        ("RwConst", "5144", "Constitution of the Republic of Rwanda (2003, herzien 2015)"),
        ("RwCont", "4724", "Law governing contracts (Rwanda, 45/2011)"),
        ("RwCo", "5095", "Law governing companies (Rwanda, 007/2021)"),
        ("RwFam", "6201", "Law governing persons and family (Rwanda, 71/2024)"),
        ("RwLab", "4725", "Law regulating labour in Rwanda (66/2018)"),
        ("RwCPC", "4173", "Law relating to civil, commercial, labour and administrative procedure (Rwanda, 22/2018)"),
        ("RwComp", "10999", "Law relating to competition and consumer protection (Rwanda, 011/2026)"),
        ("RwPen", "4119", "Law determining offences and penalties in general (Rwanda, 68/2018)"),
        ("RwData", "4116", "Law relating to the protection of personal data and privacy (Rwanda, 058/2021)"),
    ]
]
