"""Citeerregels voor Saint Lucia (#311): `art. 917A CC` (Civil Code of Saint Lucia)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "LC": Regels(
        "CC",
        ("CCP", "Companies Act", "Evidence Act", "ETA"),
        nummer=r"\d+[A-Z]{0,2}",
        namen={"CC": "Civil Code of Saint Lucia", "CCP": "Code of Civil Procedure", "Companies Act": "Companies Act",
               "Evidence Act": "Evidence Act", "ETA": "Electronic Transactions Act"},
    ),
}
