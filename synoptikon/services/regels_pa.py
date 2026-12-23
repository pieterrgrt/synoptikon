"""Citeerregels voor Panama (#316): `art. 5 Cn`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "PA": Regels(None, ("Cn",), nummer=r"\d+", namen={"Cn": "Constitución Política de la República de Panamá"}),
}
