"""Citeerregels voor Argentinië (#310): `art. 3 CCyC`, `art. 14 bis CN`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "AR": Regels(
        "CCyC",
        ("CN", "LDC", "LGS", "CPCCN"),
        nummer=r"\d+(?: (?:bis|ter|quater|quáter|quinquies|quinter))?",
        namen={"CCyC": "Código Civil y Comercial de la Nación (2015)", "CN": "Constitución de la Nación Argentina (1994)",
               "LDC": "Ley 24.240 de Defensa del Consumidor",
               "LGS": "Ley General de Sociedades 19.550", "CPCCN": "Código Procesal Civil y Comercial de la Nación (Ley 17.454)"},
    ),
}
