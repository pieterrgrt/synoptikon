"""Citeerregels voor Slowakije (#181): `§ 5 ObčZ`, `§ 37a ZMPS`.

`ObčZ` onderscheidt het Slowaakse wetboek van OZ in CZ en SI. Geïmporteerde
grondwets- en beginselenartikelen dragen zelf het voorvoegsel `Čl.`.
"""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "SK": Regels(
        "ObčZ",
        ("Ústava", "ObchZ", "ZOS", "CSP", "ZMPS"),
        stijl="§",
        nummer=r"(?:[Čč]l\.\s*)?\d+[a-z]{0,2}",
        namen={
            "ObčZ": "Občiansky zákonník (40/1964 Zb.)",
            "Ústava": "Ústava Slovenskej republiky (460/1992 Zb.)",
            "ObchZ": "Obchodný zákonník (513/1991 Zb.)",
            "ZOS": "Zákon o ochrane spotrebiteľa (108/2024 Z. z.)",
            "CSP": "Civilný sporový poriadok (160/2015 Z. z.)",
            "ZMPS": "Zákon o medzinárodnom práve súkromnom a procesnom (97/1963 Zb.)",
        },
    ),
}
