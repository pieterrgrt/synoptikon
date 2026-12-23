"""Citeerregels voor Tanzania (#313), bv. `s. 3 TzLCA`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "TZ": Regels(
        None,
        ("TzLCA", "TzSGA", "TzCA", "TzELRA", "TzFCA", "TzCPC", "TzEvA", "TzPC"),
        nummer=r"\d+[A-Z]{0,2}",
        namen={
            "TzLCA": "Law of Contract Act (Tanzania)",
            "TzSGA": "Sale of Goods Act (Tanzania)",
            "TzCA": "Companies Act (Tanzania)",
            "TzELRA": "Employment and Labour Relations Act (Tanzania)",
            "TzFCA": "Fair Competition Act (Tanzania)",
            "TzCPC": "Civil Procedure Code (Tanzania)",
            "TzEvA": "Evidence Act (Tanzania)",
            "TzPC": "Penal Code (Tanzania)",
        },
    ),
}
