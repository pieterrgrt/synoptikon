"""Registerregels voor Rusland (#310). Bron: kremlin.ru (CC BY 4.0), zie `importers/kremlin.py`.
"""
from __future__ import annotations

from .register import Wet

# Niet in de Банк документов (23-12-2026, gezocht op nummer en datum): Закон об АО (208-ФЗ, 1995) en ЗоЗПП (2300-1, 1992).
# De Банк документов bevat de tekst zoals ondertekend, niet de geconsolideerde versie (niet geverifieerd).

WETTEN: list[Wet] = [
    Wet("RU", None, "kremlin", "7279", "Гражданский кодекс РФ, часть первая"),
    Wet("RU", None, "kremlin", "8804", "Гражданский кодекс РФ, часть вторая"),
    Wet("RU", None, "kremlin", "17547", "Гражданский кодекс РФ, часть третья"),
    Wet("RU", None, "kremlin", "24743", "Гражданский кодекс РФ, часть четвертая"),
    Wet("RU", "Закон об ООО", "kremlin", "11994", "Федеральный закон «Об обществах с ограниченной ответственностью» (14-ФЗ, 1998)"),
    Wet("RU", "ГПК РФ", "kremlin", "18837", "Гражданский процессуальный кодекс РФ (138-ФЗ, 2002)"),
    Wet("RU", "АПК РФ", "kremlin", "18937", "Арбитражный процессуальный кодекс РФ (95-ФЗ, 2002)"),
    Wet("RU", "Конституция РФ", "kremlin", "constitution", "Конституция Российской Федерации", systematiek=True),
]
