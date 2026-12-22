"""Citeerregels voor Uruguay (#224): `art. 7 CRU` (Constitución de la República)."""
from __future__ import annotations

from .artikelen import _LAT, Regels

REGELS = {
    "UY": Regels(
        None,
        ("CRU",),
        nummer=rf"\d+(?:\s?(?:{_LAT}))?",
        namen={"CRU": "Constitución de la República Oriental del Uruguay (1967)"},
    ),
}
