"""Citeerregels voor Bolivia (#311): `art. 1 CC BO`-stijl, met de afkortingen hieronder."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "BO": Regels(
        "CC",
        ('CPE', 'CCom', 'CPC', 'LDC'),
        nummer=r"\d+(?:\s?(?:bis|ter))?",
        namen={
            "CC": "Código Civil",
            "CPE": "Constitución Política del Estado",
            "CCom": "Código de Comercio",
            "CPC": "Código Procesal Civil (Ley 439)",
            "LDC": "Ley General de los Derechos de las Usuarias y los Usuarios y de las Consumidoras y los Consumidores (Ley 453)",
        },
    ),
}
