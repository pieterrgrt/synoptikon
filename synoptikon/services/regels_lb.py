"""Citeerregels voor Libanon (#272): zonder afkorting is het Verbintenissenwetboek bedoeld, bv. `art. 1 CP`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "LB": Regels(
        "COC",
        ("CP", "CCom", "CPC", "CrPC"),
        nummer=r"\d+(?:-\d+|\s*مكرر(?:\s*\d+)?)?",
        namen={
            "COC": "قانون الموجبات والعقود (Verbintenissen- en contractenwet, 1932)",
            "CP": "قانون العقوبات (Strafwetboek)",
            "CCom": "قانون التجارة البرية (Handelswetboek)",
            "CPC": "قانون أصول المحاكمات المدنية (burgerlijk proces)",
            "CrPC": "قانون أصول المحاكمات الجزائية (strafproces)",
        },
    ),
}
