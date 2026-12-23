"""Registerregels voor Sierra Leone (#313). Importer `enwet`.

Sierra Leone Web (sierra-leone.org, privésite; geen robots.txt en geen voorwaarden gevonden): wetten zoals aangenomen, als pdf. (23-12-2026)
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("SL", afk, "enwet", i, t, systematiek=True) for afk, i, t in [
        ("SlCon", "sl-constitution", "Constitution of Sierra Leone, 1991"),
        ("SlCA", "sl-companies", "Companies Act, 2009 (Sierra Leone)"),
        ("SlCPA", "sl-consumer", "Consumer Protection Act, 2020 (Sierra Leone)"),
        ("SlBA", "sl-bankruptcy", "Bankruptcy Act, 2009 (Sierra Leone)"),
        ("SlCPrA", "sl-criminal-procedure", "Criminal Procedure Act, 1965 (Sierra Leone)"),
    ]
]
