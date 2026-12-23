"""Citeerregels voor Guinee en Mali (#314): zonder afkorting het Code civil (GN) of het verbintenissenrecht (ML)."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "GN": Regels(
        "CC",
        ("CP", "CPP"),
        nummer=r"\d+(?:\s*(?:bis|ter))?",
        namen={"CC": "Code civil", "CP": "Code pénal", "CPP": "Code de procédure pénale"},
    ),
    "ML": Regels(
        "RGO",
        ("CPF", "CP", "CPP", "CPCCS"),
        nummer=r"\d+(?:-\d+)?(?:\s*(?:bis|ter))?",
        namen={"RGO": "Régime général des obligations", "CPF": "Code des personnes et de la famille", "CP": "Code pénal",
               "CPP": "Code de procédure pénale", "CPCCS": "Code de procédure civile, commerciale et sociale"},
    ),
}
