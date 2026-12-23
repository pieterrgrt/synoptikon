"""Citeerregels voor Ethiopië (#313), bv. `art. 3 EthComC`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "ET": Regels(
        None,
        ("EthComC",),
        nummer=r"\d+[A-Z]{0,2}",
        namen={
            "EthComC": "Commercial Code of Ethiopia (2021)",
        },
    ),
}
