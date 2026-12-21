"""Citeerregels voor Slovenië (#181): `art. 5 OZ`, `art. 10 ZVPot`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "SI": Regels(
        "OZ",
        ("Ustava", "ZGD-1", "ZVPot", "ZPP", "ZMZPP"),
        nummer=r"\d+[a-z]?",
        namen={
            "OZ": "Obligacijski zakonik (2001)",
            "Ustava": "Ustava Republike Slovenije (1991)",
            "ZGD-1": "Zakon o gospodarskih družbah",
            "ZVPot": "Zakon o varstvu potrošnikov",
            "ZPP": "Zakon o pravdnem postopku",
            "ZMZPP": "Zakon o mednarodnem zasebnem pravu in postopku",
        },
    ),
}
