"""Register van wetten van Zuid-Australië, West-Australië en Tasmanië (#236). Bronnen:

* AU-SA: legislation.sa.gov.au (Attorney-General's Department), geldende tekst als pdf; Crawl-delay 10 (22-12-2026).
* AU-WA: legislation.wa.gov.au (Parliamentary Counsel's Office), geconsolideerde Word-HTML.
* AU-TAS: legislation.tas.gov.au (Office of Parliamentary Counsel), geldende tekst als HTML.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("AU-SA", afk, "legsa", i, t, systematiek=True) for afk, i, t in [
        ("SGA", "sale-of-goods-act-1895", "Sale of Goods Act 1895 (SA)"),
        ("LAA", "limitation-of-actions-act-1936", "Limitation of Actions Act 1936 (SA)"),
        ("FTA", "fair-trading-act-1987", "Fair Trading Act 1987 (SA)"),
        ("CLA", "civil-liability-act-1936", "Civil Liability Act 1936 (SA)"),
    ]],
    *[Wet("AU-WA", afk, "legwa", i, t, systematiek=True) for afk, i, t in [
        ("SGA", "a726", "Sale of Goods Act 1895 (WA)"),
        ("LA", "a9389", "Limitation Act 2005 (WA)"),
        ("FTA", "a146804", "Fair Trading Act 2010 (WA)"),
        ("CLA", "a4345", "Civil Liability Act 2002 (WA)"),
    ]],
    *[Wet("AU-TAS", afk, "legtas", i, t, systematiek=True) for afk, i, t in [
        ("SGA", "act-1896-014", "Sale of Goods Act 1896 (Tas)"),
        ("CLA", "act-2002-054", "Civil Liability Act 2002 (Tas)"),
    ]],
]
