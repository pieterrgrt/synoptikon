"""Citeerregels voor de Caribische staten (#260): wetten met sections, geciteerd als `s 5 SGA`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "BS": Regels(None, ("SGA", "LA", "CA"), stijl="s", nummer=r"\d+[A-Z]?",
                 namen={"SGA": "Sale of Goods Act (Ch. 337, Bahamas)", "LA": "Limitation Act (Ch. 83, Bahamas)",
                        "CA": "Companies Act (Ch. 308, Bahamas)"}),
}
