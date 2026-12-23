"""Citeerregels voor Mauritius (#313), bv. `art. 3 MCA`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "MU": Regels(
        None,
        ("MCA", "MDPA", "MWRA"),
        nummer=r"\d+[A-Z]{0,2}",
        namen={
            "MCA": "Companies Act 2001 (Mauritius)",
            "MDPA": "Data Protection Act 2017 (Mauritius)",
            "MWRA": "Workers' Rights Act 2019 (Mauritius)",
        },
    ),
}
