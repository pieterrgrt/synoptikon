"""Citeerregels voor Gabon (#311): `art. 1 Const GA`-stijl, met de afkortingen hieronder."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "GA": Regels(
        "Const",
        (),
        nummer=r"\d+",
        namen={
            "Const": "Constitution de la République Gabonaise (2024)",
        },
    ),
}
