"""Citeerregels voor de Filipijnen (#247): `art. 1156 CC` (Civil Code), `art. 2-A RPC`, `art. II.1 Const` (sectie 1 van artikel II)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "PH": Regels(
        "CC",
        ("Const", "RPC", "RCC"),
        nummer=r"(?:[IVXL]+\.)?\d+(?:-[A-Z]{1,2})?|[IVXL]+",
        namen={"CC": "Civil Code of the Philippines", "Const": "1987 Constitution", "RPC": "Revised Penal Code",
               "RCC": "Revised Corporation Code"},
    ),
}
