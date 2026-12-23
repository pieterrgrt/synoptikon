"""Citeerregels voor Vaticaanstad (#308): `art. 3 LF` (Legge fondamentale)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "VA": Regels(
        None,
        ("LF",),
        nummer=r"\d+",
        namen={"LF": "Legge fondamentale dello Stato della Città del Vaticano (2026)"},
    ),
}
