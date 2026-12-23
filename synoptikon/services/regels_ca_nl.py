"""Citeerregels voor Newfoundland en Labrador (#235): wetten met secties, geciteerd als `s. 5 Limitations Act`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "CA-NL": Regels(
        None,
        ("LA", "SGA", "CPBPA", "CA"),
        stijl="s",
        nummer=r"\d+(?:\.\d+)?[A-Z]?",
        namen={"LA": "Limitations Act (SNL1995 c. L-16.1)", "SGA": "Sale of Goods Act (RSNL1990 c. S-6)",
               "CPBPA": "Consumer Protection and Business Practices Act (SNL2009 c. C-31.1)",
               "CA": "Corporations Act (RSNL1990 c. C-36)"},
    ),
}
