"""Citeerregels voor de grondwetten uit de Political Database of the Americas (#319), bv. `art. 1 CRBV`."""
from __future__ import annotations

from ..importers.pdba import GRONDWETTEN, STATEN
from .artikelen import Regels

# Haïti nummert ook 4.1 en 12-1; in Synoptikon is dat 4-1.
REGELS = {
    code: Regels(None, (afk,), nummer=r"\d+(?:-\d+)?", namen={afk: GRONDWETTEN[wet_id][0]})
    for code, afk, wet_id in STATEN
}
