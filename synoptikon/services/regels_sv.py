"""Citeerregels voor El Salvador (#316): `art. 5 Cn`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "SV": Regels(None, ("Cn",), nummer=r"\d+", namen={"Cn": "Constitución de la República de El Salvador"}),
}
