"""Citeerregels voor Nicaragua (#316): `art. 2509 CC`, `art. 5 Cn`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "NI": Regels(
        "CC", ("Cn", "CPCN", "LPDCU"), nummer=r"\d+(?:\s?(?:bis|ter|qu[aá]ter))?",
        namen={"CC": "Código Civil de la República de Nicaragua", "Cn": "Constitución Política de la República de Nicaragua",
               "CPCN": "Código Procesal Civil (Ley 902)", "LPDCU": "Ley 842 de protección de las personas consumidoras"},
    ),
}
