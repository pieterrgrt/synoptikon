"""Citeerregels voor Zimbabwe (#318)."""
from __future__ import annotations

from .artikelen import Regels

# niet CZ: dat is de code van Tsjechië, en dan gaf "art. 5 CZ" de grondwet van Zimbabwe
REGELS: dict[str, Regels] = {
    "ZW": Regels(None, ("CoZ",), stijl="s", nummer=r"\d+[A-Z]?", namen={"CoZ": "Constitution of Zimbabwe"}),
}
