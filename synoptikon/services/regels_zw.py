"""Citeerregels voor Zimbabwe (#318)."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "ZW": Regels(None, ("CZ",), stijl="s", nummer=r"\d+[A-Z]?", namen={"CZ": "Constitution of Zimbabwe"}),
}
