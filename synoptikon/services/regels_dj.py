"""Citeerregels voor Djibouti (#318)."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "DJ": Regels(
        None,
        ("CTD", "CFD", "LCC"),
        nummer=r"\d+(?:\s?(?:bis|ter|quater))?",
        namen={"CTD": "Code du travail (Djibouti)", "CFD": "Code de la famille (Djibouti)",
               "LCC": "Loi sur la concurrence et la protection du consommateur (Djibouti)"},
    ),
}
