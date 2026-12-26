"""Citeerregels voor Monaco (#62): `art. 1229 CCMC`; nummers als `77-2-1`, `410-21`, `10bis` en `22 ancien`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "MC": Regels(
        "CCMC", ("ConstMC", "CComMC", "CDIPMC", "CPCMC", "CPenMC", "CPPMC", "CMerMC", "CEnvMC", "LPDMC", "LNumMC", "LCTMC"),
        stijl="art", nummer=r"(?:[LOA]\. )?\d+(?:-\d+)*(?:\s?(?:bis|ter|quater|ancien))?", 
        namen={"CCMC": "Code civil (Monaco)", "ConstMC": "Constitution de la Principauté de Monaco (1962)", "CComMC": "Code de commerce (Monaco)",
               "CDIPMC": "Code de droit international privé (Monaco)", "CPCMC": "Code de procédure civile (Monaco)", "CPenMC": "Code pénal (Monaco)",
               "CPPMC": "Code de procédure pénale (Monaco)", "CMerMC": "Code de la mer (Monaco)", "CEnvMC": "Code de l'environnement (Monaco)",
               "LPDMC": "Loi n° 1.565 relative à la protection des données personnelles", "LNumMC": "Loi n° 1.383 pour une Principauté numérique",
               "LCTMC": "Loi n° 729 concernant le contrat de travail"}),
}
