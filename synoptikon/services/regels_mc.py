"""Citeerregels voor Monaco (#62): `art. 1229 CCMC`; nummers als `410-21°` en `10 bis`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "MC": Regels("CCMC", (), stijl="art", nummer=r"\d+(?:-\d+°?)?(?:\s(?:bis|ter|quater))?", namen={"CCMC": "Code civil (Monaco)"}),
}
