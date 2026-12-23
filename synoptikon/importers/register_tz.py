"""Registerregels voor Tanzania (#313). Importer `enwet`.

Office of the Attorney General (oagmis.oag.go.tz; robots.txt laat alles toe): herziene wetten als pdf met tekstlaag. (23-12-2026)
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("TZ", afk, "enwet", i, t, systematiek=True) for afk, i, t in [
        ("TzLCA", "tz-contract", "Law of Contract Act (Tanzania)"),
        ("TzSGA", "tz-sale-of-goods", "Sale of Goods Act (Tanzania)"),
        ("TzCA", "tz-companies", "Companies Act (Tanzania)"),
        ("TzELRA", "tz-employment", "Employment and Labour Relations Act (Tanzania)"),
        ("TzFCA", "tz-competition", "Fair Competition Act (Tanzania)"),
        ("TzCPC", "tz-civil-procedure", "Civil Procedure Code (Tanzania)"),
        ("TzEvA", "tz-evidence", "Evidence Act (Tanzania)"),
        ("TzPC", "tz-penal-code", "Penal Code (Tanzania)"),
    ]
]
