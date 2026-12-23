"""Citeerregels voor Ecuador en Equatoriaal-Guinea (#315): `art. 66 CRE`, `art. 13 LFGE`."""
from __future__ import annotations

from .artikelen import _LAT, Regels

_NUMMER = rf"\d+(?:\s?(?:{_LAT}))?"

REGELS = {
    "EC": Regels(None, ("CRE",), nummer=_NUMMER, namen={"CRE": "Constitución de la República del Ecuador"}),
    "GQ": Regels(None, ("LFGE",), nummer=_NUMMER, namen={"LFGE": "Ley Fundamental de Guinea Ecuatorial"}),
}
