"""Citeerregels voor de Maldiven (#317): artikelen van de grondwet."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "MV": Regels(None, ("Const",), nummer=r"\d+", namen={"Const": "Constitution of the Maldives"}),
}
