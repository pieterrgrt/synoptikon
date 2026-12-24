"""Citeerregels voor Rwanda (#317), bv. `art. 3 RwConst`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "RW": Regels(
        None,
        ("RwConst", "RwCont", "RwCo", "RwFam", "RwLab", "RwCPC", "RwComp", "RwPen", "RwData"),
        nummer=r"\d+[A-Z]{0,2}",
        namen={
            "RwConst": "Constitution of the Republic of Rwanda (2003, herzien 2015)",
            "RwCont": "Law governing contracts (Rwanda, 45/2011)",
            "RwCo": "Law governing companies (Rwanda, 007/2021)",
            "RwFam": "Law governing persons and family (Rwanda, 71/2024)",
            "RwLab": "Law regulating labour in Rwanda (66/2018)",
            "RwCPC": "Law relating to civil, commercial, labour and administrative procedure (Rwanda, 22/2018)",
            "RwComp": "Law relating to competition and consumer protection (Rwanda, 011/2026)",
            "RwPen": "Law determining offences and penalties in general (Rwanda, 68/2018)",
            "RwData": "Law relating to the protection of personal data and privacy (Rwanda, 058/2021)",
        },
    ),
}
