"""Citeerregels voor Sierra Leone (#313), bv. `s. 3 SlCon`."""
from __future__ import annotations

from ..importers.register_sl import WETTEN
from .artikelen import Regels

REGELS = {"SL": Regels(None, tuple(w.wet for w in WETTEN), nummer=r"\d+[A-Z]{0,2}", namen={w.wet: w.titel for w in WETTEN})}
