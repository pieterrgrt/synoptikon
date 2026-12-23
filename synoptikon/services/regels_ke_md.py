"""Citeerregels voor Kenia en Moldavië (#319)."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "KE": Regels(None, ("CoK",), stijl="s", nummer=r"\d+", namen={"CoK": "Constitution of Kenya"}),
    "MD": Regels(None, ("CoRM",), stijl="s", nummer=r"\d+(?:-\d+)?", namen={"CoRM": "Constitution of the Republic of Moldova"}),
}
