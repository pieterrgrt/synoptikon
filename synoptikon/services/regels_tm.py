"""Citeerregels voor Turkmenistan (#317): artikelen, ook ingevoegde als 91-1."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "TM": Regels(
        "ГК ТМ",
        ("ГПК ТМ", "ТК ТМ", "СК ТМ"),
        nummer=r"\d+(?:-\d+)?",
        namen={"ГК ТМ": "Гражданский кодекс Туркменистана", "ГПК ТМ": "Гражданский процессуальный кодекс Туркменистана",
               "ТК ТМ": "Трудовой кодекс Туркменистана", "СК ТМ": "Семейный кодекс Туркменистана"},
    ),
}
