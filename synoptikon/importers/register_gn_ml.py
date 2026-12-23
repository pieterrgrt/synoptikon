"""Registerregels voor Guinee en Mali (#314): wetboeken als pdf met tekstlaag; zie `jo_fr.py`.

De grondwetten ontbreken: Guinee toont op de officiële site nog het overgangshandvest van 2021, die van Mali staat
niet onder de codes. Vennootschapsrecht is in beide landen OHADA-recht. In de pdf van het Guinese strafwetboek
ontbreken artikel 1 en 2 in de tekstlaag.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("GN", None, "jo_fr", "gn-civil", "Code civil (2019)", systematiek=True),
    Wet("GN", "CP", "jo_fr", "gn-penal", "Code pénal (2016)", systematiek=True),
    Wet("GN", "CPP", "jo_fr", "gn-procedure-penale", "Code de procédure pénale (2016)", systematiek=True),
    Wet("ML", None, "jo_fr", "ml-obligations", "Régime général des obligations (1987)", systematiek=True),
    Wet("ML", "CPF", "jo_fr", "ml-famille", "Code des personnes et de la famille (2011)", systematiek=True),
    Wet("ML", "CP", "jo_fr", "ml-penal", "Code pénal (2024)", systematiek=True),
    Wet("ML", "CPP", "jo_fr", "ml-procedure-penale", "Code de procédure pénale (2024)", systematiek=True),
    Wet("ML", "CPCCS", "jo_fr", "ml-procedure-civile", "Code de procédure civile, commerciale et sociale (1999, à jour 2009)", systematiek=True),
]
