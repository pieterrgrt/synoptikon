"""Citeerregels voor de Seychellen (#313), bv. `s. 3 SeyCC`."""
from __future__ import annotations

from ..importers.register_syc import WETTEN
from .artikelen import Regels

REGELS = {"SYC": Regels(None, tuple(w.wet for w in WETTEN), nummer=r"\d+[A-Z]{0,2}", namen={w.wet: w.titel for w in WETTEN})}
