"""Citeerregels voor Cambodja (#315)."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "KH": Regels(None, ("CONST", "LCE", "D38"), nummer=r"\d+", namen={
        "CONST": "Constitution of the Kingdom of Cambodia", "LCE": "Law on Commercial Enterprises",
        "D38": "Decree 38 on Contract and Other Liabilities"}),
}
