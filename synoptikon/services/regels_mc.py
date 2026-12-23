"""Citeerregels voor Monaco (#62): `art. 1229 CCMC`; nummers als `77-2-1`, `410-21`, `10bis` en `22 ancien`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "MC": Regels("CCMC", (), stijl="art", nummer=r"\d+(?:-\d+)*(?:\s?(?:bis|ter|quater|ancien))?", namen={"CCMC": "Code civil (Monaco)"}),
}
