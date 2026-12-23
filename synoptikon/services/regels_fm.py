"""Citeerregels voor Micronesia (#311): `s 103 FSMC 34`, `s 4.3 Const. FSM` (artikel IV, sectie 3)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "FM": Regels(
        None,
        ("Const. FSM", "FSMC 6", "FSMC 32", "FSMC 33", "FSMC 34", "FSMC 36"),
        stijl="s",
        nummer=r"\d+(?:\.\d+)?[A-Z]?",
        namen={"Const. FSM": "Constitution of the Federated States of Micronesia",
               "FSMC 6": "FSM Code, Title 6: Judicial Procedure", "FSMC 32": "FSM Code, Title 32: Business Regulations",
               "FSMC 33": "FSM Code, Title 33: Commercial Law", "FSMC 34": "FSM Code, Title 34: Consumer Protection",
               "FSMC 36": "FSM Code, Title 36: Corporations and Business Associations"},
    ),
}
