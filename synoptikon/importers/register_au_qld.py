"""Register van wetten van Queensland (#186). Bron: Queensland Legislation (legislation.qld.gov.au, Office of the
Queensland Parliamentary Counsel), geldende tekst; robots.txt sluit alleen /admin/, /view/html/compare/ en /view/pdf/ uit
(22-12-2026); licentie CC BY 4.0. Id = document-id van de site.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("AU-QLD", afk, "legislation_qld", i, t, systematiek=True) for afk, i, t in [
        ("CQ", "act-2001-080", "Constitution of Queensland 2001"),
        ("LAA", "act-1974-075", "Limitation of Actions Act 1974 (Qld)"),
        ("SGA", "act-1896-006", "Sale of Goods Act 1896 (Qld)"),
        ("FTA", "act-1989-084", "Fair Trading Act 1989 (Qld)"),
        ("PA", "act-1891-007", "Partnership Act 1891 (Qld)"),
        ("CPA", "act-2011-045", "Civil Proceedings Act 2011 (Qld)"),
    ]],
]
