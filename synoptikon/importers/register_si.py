"""Register van de Sloveense kernwetten (PISRS, regio "europa").

Eén regel per wet: stelsel, citeerafkorting (`None` = de hoofdcodificatie
Obligacijski zakonik), importer, de PISRS-id (`zunanjiId`, zoals `ZAKO1263`) en de titel.
De ids zijn nagekeken op pisrs.si op 18-12-2026; de tekst komt uit de nieuwste
onofficiële geconsolideerde tekst (NPB) die PISRS aanbiedt.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("SI", None, "pisrs", "ZAKO1263", "Obligacijski zakonik (OZ)"),
    Wet("SI", "URS", "pisrs", "USTA1", "Ustava Republike Slovenije", systematiek=True),
    Wet("SI", "ZGD-1", "pisrs", "ZAKO4291", "Zakon o gospodarskih družbah (ZGD-1)", systematiek=True),
    Wet("SI", "ZVPot-1", "pisrs", "ZAKO7054", "Zakon o varstvu potrošnikov (ZVPot-1)", systematiek=True),
    Wet("SI", "ZPP", "pisrs", "ZAKO1212", "Zakon o pravdnem postopku (ZPP)", systematiek=True),
    Wet("SI", "ZMZPP", "pisrs", "ZAKO1258", "Zakon o mednarodnem zasebnem pravu in postopku (ZMZPP)", systematiek=True),
    Wet("SI", "SPZ", "pisrs", "ZAKO3242", "Stvarnopravni zakonik (SPZ)", systematiek=True),
]
