"""Register van de Kroatische kernwetten (Narodne novine, ELI; #182).

Ustav, ZTD en ZPP zijn officiële pročišćeni tekstovi van 2010/2011; ZOO, ZZP en
ZMPP zijn oorspronkelijke wetten. Latere wijzigingen zijn niet verwerkt. Deze
publicaties zijn dus geen actuele consolidaties. De ids en wijzigingsketens zijn
op 21-12-2026 gecontroleerd.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("HR", None, "narodne", "sluzbeni/2005/35/707", "Zakon o obveznim odnosima", systematiek=True),
    Wet("HR", "Ustav", "narodne", "sluzbeni/2010/85/2422", "Ustav Republike Hrvatske", systematiek=True),
    Wet("HR", "ZTD", "narodne", "sluzbeni/2011/152/3144", "Zakon o trgovačkim društvima", systematiek=True),
    Wet("HR", "ZZP", "narodne", "sluzbeni/2022/19/203", "Zakon o zaštiti potrošača", systematiek=True),
    Wet("HR", "ZPP", "narodne", "sluzbeni/2011/148/2993", "Zakon o parničnom postupku", systematiek=True),
    Wet("HR", "ZMPP", "narodne", "sluzbeni/2017/101/2319", "Zakon o međunarodnom privatnom pravu", systematiek=True),
]
