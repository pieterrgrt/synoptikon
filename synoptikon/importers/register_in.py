"""Registerregels voor India (#487). Bron: Zenodo-dataset van de Central Acts (CC BY 4.0), zie `importers/india_acts.py`.
De Grondwet en de DPDP Act 2023 staan niet in de dataset.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("IN", "Contract Act 1872", "india_acts", "A1872-9.json", "The Indian Contract Act, 1872", systematiek=True),
    Wet("IN", "SGA 1930", "india_acts", "193003.json", "The Sale of Goods Act, 1930", systematiek=True),
    Wet("IN", "Companies Act 2013", "india_acts", "A2013-18.json", "The Companies Act, 2013", systematiek=True),
    Wet("IN", "CPA 2019", "india_acts", "a2019-35.json", "The Consumer Protection Act, 2019", systematiek=True),
    Wet("IN", "CPC 1908", "india_acts", "A1908-05.json", "The Code of Civil Procedure, 1908", systematiek=True),
]
