"""Citeerregels voor Wit-Rusland (#234): `art. 1 ГК` (Burgerlijk Wetboek), `art. 5 ГПК`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "BY": Regels(
        "ГК РБ",
        ("ГПК РБ", "ЗоЗПП", "Конст. РБ"),
        nummer=r"\d+(?:-\d+)?",
        namen={"ГК РБ": "Гражданский кодекс Республики Беларусь", "ГПК РБ": "Гражданский процессуальный кодекс", "ЗоЗПП": "Закон «О защите прав потребителей»",
               "Конст. РБ": "Конституция Республики Беларусь"},
    ),
}
