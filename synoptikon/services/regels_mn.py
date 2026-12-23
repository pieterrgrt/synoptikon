"""Citeerregels voor Mongolië (#257): `art. 5 UH` (Grondwet) en `art. 42-1 IH` (Burgerlijk Wetboek, ingevoegd artikel)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "MN": Regels(
        None,
        ("UH", "IH"),
        nummer=r"\d+(?:-\d+)?",
        namen={"UH": "Монгол Улсын Үндсэн хууль (1992)", "IH": "Иргэний хууль (2002)"},
    ),
}
