"""Citeerregels voor Congo, de Comoren en Algerije (#314)."""
from __future__ import annotations

from .artikelen import Regels

_NUMMER = r"\d+(?:-\d+)?(?:\s*(?:bis|ter))?"

REGELS = {
    "CG": Regels(None, ("Const",), nummer=_NUMMER, namen={"Const": "Constitution (2015)"}),
    "KM": Regels("CC", ("CPP",), nummer=_NUMMER, namen={"CC": "Code civil (1974)", "CPP": "Code de procédure pénale"}),
    "DZ": Regels(None, ("Const",), nummer=_NUMMER, namen={"Const": "Constitution (2020)"}),
}
