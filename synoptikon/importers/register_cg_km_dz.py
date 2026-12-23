"""Registerregels voor Congo, de Comoren en Algerije (#314): pdf's met tekstlaag; zie `jo_fr.py`.

Wat ontbreekt, ontbreekt omdat de officiële pdf een scan is: in Congo de wetboeken (arbeid, strafvordering,
familie), in de Comoren het strafwetboek, in Algerije het Code civil (1975) en de andere wetboeken. Vennootschapsrecht
is in Congo en de Comoren OHADA-recht.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("CG", "Const", "jo_fr", "cg-constitution", "Constitution de la République du Congo (2015)", systematiek=True),
    Wet("KM", None, "jo_fr", "km-civil", "Code civil (1974)", systematiek=True),
    Wet("KM", "CPP", "jo_fr", "km-procedure-penale", "Code de procédure pénale (2014)", systematiek=True),
    Wet("DZ", "Const", "jo_fr", "dz-constitution", "Constitution de la République algérienne (2020)", systematiek=True),
]
