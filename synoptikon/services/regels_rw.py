"""Citeerregels voor Rwanda (#317), bv. `art. 64 RwCont`."""
from __future__ import annotations

from ..importers.register_rw import WETTEN
from .artikelen import Regels

REGELS = {"RW": Regels(None, tuple(w.wet for w in WETTEN), nummer=r"\d+[A-Z]{0,2}", namen={w.wet: w.titel for w in WETTEN})}
