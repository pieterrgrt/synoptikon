"""Registerregels voor Libanon (#272): de wetboeken uit Legiliban; zie `legiliban.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("LB", None, "legiliban", "244226", "قانون الموجبات والعقود", systematiek=True),
    *[Wet("LB", afk, "legiliban", wet_id, titel, systematiek=True) for afk, wet_id, titel in (
        ("CP", "244611", "قانون العقوبات"),
        ("CCom", "244586", "قانون التجارة البرية"),
        ("CPC", "244565", "قانون اصول المحاكمات المدنية"),
        ("CrPC", "244483", "قانون اصول المحاكمات الجزائية"),
    )],
]
