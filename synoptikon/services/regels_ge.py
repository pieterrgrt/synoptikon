"""Citeerregels voor Georgië (#239): `art. 1 CC` (Burgerlijk Wetboek), `art. 18^1 CC`, `art. 5 Const`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "GE": Regels(
        "CC",
        ("Const", "CPC", "CrC", "AAC"),
        nummer=r"\d+(?:\^\d+)?",
        namen={"CC": "საქართველოს სამოქალაქო კოდექსი (Burgerlijk Wetboek)", "Const": "საქართველოს კონსტიტუცია",
               "CPC": "საქართველოს სამოქალაქო საპროცესო კოდექსი", "CrC": "საქართველოს სისხლის სამართლის კოდექსი",
               "AAC": "საქართველოს ზოგადი ადმინისტრაციული კოდექსი"},
    ),
}
