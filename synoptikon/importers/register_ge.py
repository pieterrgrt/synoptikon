"""Registerregels voor Georgië (#239). Bron: Matsne (matsne.gov.ge), geconsolideerde HTML per document.

Ids nagekeken op 22-12-2026 (titel in `<title>`): 30346 Constitutie, 31702 Burgerlijk Wetboek, 16426 Strafwetboek,
29962 Burgerlijk Proceswetboek, 16270 Algemeen Administratief Wetboek. robots.txt: Crawl-delay 10, het documentpad
is toegestaan.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("GE", None, "matsne", "31702", "საქართველოს სამოქალაქო კოდექსი", systematiek=True),
    Wet("GE", "Const", "matsne", "30346", "საქართველოს კონსტიტუცია", systematiek=True),
    Wet("GE", "CPC", "matsne", "29962", "საქართველოს სამოქალაქო საპროცესო კოდექსი", systematiek=True),
    Wet("GE", "CrC", "matsne", "16426", "საქართველოს სისხლის სამართლის კოდექსი", systematiek=True),
    Wet("GE", "AAC", "matsne", "16270", "საქართველოს ზოგადი ადმინისტრაციული კოდექსი", systematiek=True),
]
