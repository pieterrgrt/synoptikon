"""Citeerregels voor Egypte (#203)."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "EG": Regels(None, ("CstEG",), stijl="art", nummer=r"\d+(?:\s*مكرر\S*)?", namen={"CstEG": "دستور جمهورية مصر العربية (grondwet, 2014)"}),
}
