"""Registerregels voor Armenië (#310). Bron: ARLIS (arlis.am), Burgerlijk Wetboek (akte 74658) en Grondwet (102510).

Er is geen robots.txt (404) en geen licentie; alleen een copyrightregel van het ministerie van Justitie
(23-12-2026). Vennootschaps-, consumenten- en procesrecht staan er nog niet in.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("AM", "ՔՕ", "arlis", "74658", "ՀՀ քաղաքացիական օրենսգիրք", systematiek=True),
    Wet("AM", "ՍՀՄ", "arlis", "102510", "ՀՀ Սահմանադրություն", systematiek=True),
]
