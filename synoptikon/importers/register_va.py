"""Registerregels voor Vaticaanstad (#308). Bron: vaticanstate.va, wetten als pdf (Joomla/Phoca Download).

robots.txt (23-12-2026) verbiedt alleen systeemmappen. Alleen de Legge fondamentale (31 juli 2026) is opgenomen: de overige
wetten staan als losse pdf's per onderwerp zonder vast overzicht, en het burgerlijk recht is grotendeels Italiaans recht
dat via de wet op de rechtsbronnen wordt overgenomen (die wet staat niet tussen de gevonden downloads).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("VA", "LF", "vaticanstate", "315", "Legge fondamentale dello Stato della Città del Vaticano (31 luglio 2026)", systematiek=True),
]
