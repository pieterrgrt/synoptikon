"""Citeerregels voor Ethiopië (#313), bv. `art. 5 EthComC`."""
from __future__ import annotations

from ..importers.register_et import WETTEN
from .artikelen import Regels

REGELS = {"ET": Regels(None, tuple(w.wet for w in WETTEN), nummer=r"\d+[A-Z]{0,2}", namen={w.wet: w.titel for w in WETTEN})}
