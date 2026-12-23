"""Citeerregels voor Queensland (#186): wetten met secties, geciteerd als `s. 10 Limitation of Actions Act 1974 (Qld)`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "AU-QLD": Regels(
        None,
        ("CQ", "LAA", "SGA", "FTA", "PA", "CPA"),
        stijl="s",
        nummer=r"\d+[A-Z]{0,2}",
        namen={"CQ": "Constitution of Queensland 2001", "LAA": "Limitation of Actions Act 1974 (Qld)",
               "SGA": "Sale of Goods Act 1896 (Qld)", "FTA": "Fair Trading Act 1989 (Qld)",
               "PA": "Partnership Act 1891 (Qld)", "CPA": "Civil Proceedings Act 2011 (Qld)"},
    ),
}
