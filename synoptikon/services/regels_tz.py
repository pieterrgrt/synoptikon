"""Citeerregels voor Tanzania (#313), bv. `s. 3 TzLCA`."""
from __future__ import annotations

from ..importers.register_tz import WETTEN
from .artikelen import Regels

REGELS = {"TZ": Regels(None, tuple(w.wet for w in WETTEN), nummer=r"\d+[A-Z]{0,2}", namen={w.wet: w.titel for w in WETTEN})}
