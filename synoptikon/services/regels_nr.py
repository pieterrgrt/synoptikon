"""Citeerregels voor Nauru (#317): secties (in de grondwet "Article"), geciteerd als `s. 5 Limitation Act 2017`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "NR": Regels(
        None,
        ("CNR", "IA", "CA", "CPA", "BNRA", "SPAA", "LA"),
        stijl="s",
        nummer=r"\d+[A-Z]{0,3}",
        namen={"CNR": "Constitution of Naoero 1968", "IA": "Interpretation Act 2011 (Nauru)", "CA": "Corporations Act 1972 (Nauru)",
               "CPA": "Consumer Protection Act 2024 (Nauru)", "BNRA": "Business Names Registration Act 2018 (Nauru)",
               "SPAA": "Succession, Probate and Administration Act 1976 (Nauru)", "LA": "Limitation Act 2017 (Nauru)"},
    ),
}
