"""Registerregels voor Saint Lucia (#311). Bron: Revised Laws (2023), zie `importers/laws_lc.py`."""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("LC", a, "laws_lc", i, t, systematiek=True) for a, i, t in [
    ("CC", "civil-code-of-saint-lucia", "Civil Code of Saint Lucia"),
    ("CCP", "code-of-civil-procedure", "Code of Civil Procedure"),
    ("Companies Act", "companies-act", "Companies Act"),
    ("Evidence Act", "evidence-act", "Evidence Act"),
    ("ETA", "electronic-transaction-act", "Electronic Transactions Act"),
]]
