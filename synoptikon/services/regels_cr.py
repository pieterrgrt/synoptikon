"""Citeerregels voor Costa Rica (#253): `art. 45 CPCR` (Constitución Política), `art. 1045 CCCR` (Código Civil)."""
from __future__ import annotations

from .artikelen import _LAT, Regels

REGELS = {
    "CR": Regels(
        None,
        ("CPCR", "CCCR"),
        nummer=rf"\d+(?:\s?(?:{_LAT}))?",
        namen={"CPCR": "Constitución Política de Costa Rica", "CCCR": "Código Civil de Costa Rica"},
    ),
}
