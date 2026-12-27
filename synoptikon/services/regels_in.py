"""Citeerregels voor India (#487): common law met Acts; "s 10 Contract Act 1872", "s. 8 CPA 2019"."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "IN": Regels(
        None,
        ("Contract Act 1872", "SGA 1930", "Companies Act 2013", "CPA 2019", "CPC 1908"),
        stijl="s",
        nummer=r"\d+[A-Z]{0,3}",
        namen={"Contract Act 1872": "The Indian Contract Act, 1872", "SGA 1930": "The Sale of Goods Act, 1930",
               "Companies Act 2013": "The Companies Act, 2013", "CPA 2019": "The Consumer Protection Act, 2019",
               "CPC 1908": "The Code of Civil Procedure, 1908"},
    ),
}
