"""Register van wetten van Canadese provincies en territoria zonder eigen `register_<provincie>.py` (#251).

* CA-ON: Ontario e-Laws (ontario.ca/laws), officiële geconsolideerde tekst. robots.txt (22-12-2026): Crawl-delay 1, `/laws/`
  niet uitgesloten. De tekst komt uit de JSON-API van de e-Laws-app, zie `importers/ontario.py`. Id = e-Laws-code.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("CA-ON", afk, "ontario", i, t, systematiek=True) for afk, i, t in [
        ("OBCA", "90b16", "Business Corporations Act (RSO 1990 c. B.16)"),
        ("SGA", "90s01", "Sale of Goods Act (RSO 1990 c. S.1)"),
        ("CPA", "02c30", "Consumer Protection Act, 2002 (SO 2002 c. 30, Sched. A)"),
        ("LA", "02l24", "Limitations Act, 2002 (SO 2002 c. 24, Sched. B)"),
        ("CJA", "90c43", "Courts of Justice Act (RSO 1990 c. C.43)"),
    ]],
]
