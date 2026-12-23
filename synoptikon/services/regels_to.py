"""Citeerregels voor Tonga (#312): `s 46 CA`; in de grondwet heten de artikelen clauses."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "TO": Regels(None, ("CONST", "CIVL", "CA"), stijl="s", nummer=r"\d+[A-Z]{0,2}",
                 namen={"CONST": "Constitution of Tonga", "CIVL": "Civil Law Act", "CA": "Companies Act"}),
}
