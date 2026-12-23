"""Citeerregels voor de Seychellen (#313), bv. `art. 3 SeyCon`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "SYC": Regels(
        None,
        ("SeyCon", "SeyCC", "SeyCCP", "SeyDPA"),
        nummer=r"\d+[A-Z]{0,2}",
        namen={
            "SeyCon": "Constitution of the Republic of Seychelles",
            "SeyCC": "Civil Code of Seychelles",
            "SeyCCP": "Seychelles Code of Civil Procedure",
            "SeyDPA": "Data Protection Act 2023 (Seychelles)",
        },
    ),
}
