"""Registerregels voor Rusland (#310). Bron: kremlin.ru (CC BY 4.0), zie `importers/kremlin.py`.

Deel 3 van het Burgerlijk Wetboek (146-ФЗ: erfrecht en internationaal privaatrecht) staat er nog niet in: het
documentnummer is nog niet gevonden.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("RU", None, "kremlin", "7279", "Гражданский кодекс РФ, часть первая"),
    Wet("RU", None, "kremlin", "8804", "Гражданский кодекс РФ, часть вторая"),
    Wet("RU", None, "kremlin", "24743", "Гражданский кодекс РФ, часть четвертая"),
    Wet("RU", "Конституция РФ", "kremlin", "constitution", "Конституция Российской Федерации", systematiek=True),
]
