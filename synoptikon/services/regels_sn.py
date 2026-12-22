"""Citeerregels voor Senegal (#225): `art. 1 CSN` (Constitution de la République du Sénégal)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "SN": Regels(
        None,
        ("CSN",),
        nummer=r"\d+(?:-\d+)?",
        namen={"CSN": "Constitution de la République du Sénégal (2001, modifiée)"},
    ),
}
