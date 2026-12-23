"""Registerregels voor Rusland (#310). Bron: kremlin.ru (CC BY 4.0), zie `importers/kremlin.py`.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("RU", None, "kremlin", "7279", "Гражданский кодекс РФ, часть первая"),
    Wet("RU", None, "kremlin", "8804", "Гражданский кодекс РФ, часть вторая"),
    Wet("RU", None, "kremlin", "17547", "Гражданский кодекс РФ, часть третья"),
    Wet("RU", None, "kremlin", "24743", "Гражданский кодекс РФ, часть четвертая"),
    Wet("RU", "Конституция РФ", "kremlin", "constitution", "Конституция Российской Федерации", systematiek=True),
]
