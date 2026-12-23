"""Citeerregels voor Congo, de Comoren en Algerije (#314). Niet "Const": dat vangt ook "Constitution" van Ierland."""
from __future__ import annotations

from .artikelen import Regels

_NUMMER = r"\d+(?:-\d+)?(?:\s*(?:bis|ter))?"

REGELS = {
    "CG": Regels(None, ("CRC",), nummer=_NUMMER, namen={"CRC": "Constitution du Congo"}),
    "KM": Regels("CC", ("CPP",), nummer=_NUMMER, namen={"CC": "Code civil des Comores", "CPP": "Code de procédure pénale des Comores"}),
    "DZ": Regels(None, ("CADP",), nummer=_NUMMER, namen={"CADP": "Constitution algérienne"}),
}
