"""Citeerregels voor Kroatië (#182): `art. 1 ZOO`, `art. 71.a ZMPP`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "HR": Regels(
        "ZOO",
        ("Ustav", "ZTD", "ZZP", "ZPP", "ZMPP"),
        nummer=r"\d+(?:\.[a-zčćžšđ]+)?",
        namen={
            "ZOO": "Zakon o obveznim odnosima (2005)",
            "Ustav": "Ustav Republike Hrvatske",
            "ZTD": "Zakon o trgovačkim društvima",
            "ZZP": "Zakon o zaštiti potrošača",
            "ZPP": "Zakon o parničnom postupku",
            "ZMPP": "Zakon o međunarodnom privatnom pravu (2017)",
        },
    ),
}
