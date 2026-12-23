"""Registerregels voor Servië (#316). Bron: PIS, zie `importers/pisrs_rs.py`; de teksten staan in het Cyrillisch."""
from __future__ import annotations

from .register import Wet

_E = "/eli/rep/"
WETTEN: list[Wet] = [
    Wet("RS", None, "pisrs_rs", _E + "slsfrj/skupstina/zakon/1978/29/1", "Закон о облигационим односима"),
    *[Wet("RS", afk, "pisrs_rs", _E + "sgrs/skupstina/" + i, t, systematiek=True) for afk, i, t in [
        ("Ustav", "ustav/2006/98/1", "Устав Републике Србије"),
        ("ZPD", "zakon/2011/36/1", "Закон о привредним друштвима"),
        ("ZZP", "zakon/2021/88/1", "Закон о заштити потрошача"),
        ("ZPP", "zakon/2011/72/2", "Закон о парничном поступку"),
    ]],
]
