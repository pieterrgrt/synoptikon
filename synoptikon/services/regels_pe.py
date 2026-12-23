"""Citeerregels voor Peru (#316): `art. 1969 CC`, `art. 2 Const`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "PE": Regels("CC", ("Const",), nummer=r"\d+(?:-[A-K])?",
                 namen={"CC": "Código Civil (1984, uitgave van 2014)", "Const": "Constitución Política del Perú (1993)"}),
}
