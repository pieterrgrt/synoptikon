"""Citeerregels voor Nigeria (#203): `s 3 BEA`.

De namen dragen "LFN 2004", anders zou "Trade Marks Act 1994" (VK) als Nigeriaanse wet gelezen worden.
"""
from __future__ import annotations

from .artikelen import Regels

_NAMEN = {
    "InterpA": "Interpretation Act, LFN 2004", "BEA": "Bills of Exchange Act, LFN 2004", "LUA": "Land Use Act, LFN 2004",
    "FJA": "Foreign Judgments (Reciprocal Enforcement) Act, LFN 2004", "HPA": "Hire-Purchase Act, LFN 2004",
    "SCPA": "Sheriffs and Civil Process Act, LFN 2004", "PDA": "Patents and Designs Act, LFN 2004", "TMA": "Trade Marks Act, LFN 2004", "LabA": "Labour Act, LFN 2004",
}
REGELS: dict[str, Regels] = {"NG": Regels(None, tuple(_NAMEN), stijl="s", nummer=r"\d+[A-Z]?", namen=_NAMEN)}
