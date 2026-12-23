"""Citeerregels voor de Marshalleilanden (#312): `§ 405 CPA`; de grondwet als `§ 2.4 CONST` (article 2, section 4)."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "MH": Regels(None, ("CONST", "BCA", "CPA", "CPROC"), stijl="§", nummer=r"\d+(?:\.\d+)?[A-Z]?",
                 namen={"CONST": "Constitution of the Republic of the Marshall Islands", "BCA": "Business Corporations Act",
                        "CPA": "Consumer Protection Act", "CPROC": "Civil Procedure Act"}),
}
