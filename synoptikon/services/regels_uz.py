"""Citeerregels voor Oezbekistan (#226): `art. 1 KUZ` (Konstitutsiya van de Republiek Oezbekistan, 2023)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "UZ": Regels(
        None,
        ("KUZ",),
        nummer=r"\d+(?:-\d+)?",
        namen={"KUZ": "Ўзбекистон Республикаси Конституцияси (2023)"},
    ),
}
