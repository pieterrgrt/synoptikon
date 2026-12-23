"""Citeerregels voor Macau (#62): `art. 477 CCM`; ingevoegde artikelen als `937-A`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "MO": Regels("CCM", (), stijl="art", nummer=r"\d+(?:-[A-Z]+)?", namen={"CCM": "Código Civil (Macau)"}),
}
