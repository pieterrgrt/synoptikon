"""Registerregels voor India (#487, #504). Vijf kernwetten uit de Zenodo-dataset van de Central Acts (CC BY 4.0), zie
`importers/india_acts.py`; de Grondwet en de DPDP Act 2023 staan niet in die dataset en komen uit de officiële pdf's
(`importers/india_pdf.py`).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("IN", "Contract Act 1872", "india_acts", "A1872-9.json", "The Indian Contract Act, 1872", systematiek=True),
    Wet("IN", "SGA 1930", "india_acts", "193003.json", "The Sale of Goods Act, 1930", systematiek=True),
    Wet("IN", "Companies Act 2013", "india_acts", "A2013-18.json", "The Companies Act, 2013", systematiek=True),
    Wet("IN", "CPA 2019", "india_acts", "a2019-35.json", "The Consumer Protection Act, 2019", systematiek=True),
    Wet("IN", "CPC 1908", "india_acts", "A1908-05.json", "The Code of Civil Procedure, 1908", systematiek=True),
    Wet("IN", "Constitution of India", "india_pdf", "in-constitution", "The Constitution of India", systematiek=True),
    Wet("IN", "DPDP Act 2023", "india_pdf", "in-dpdp", "The Digital Personal Data Protection Act, 2023", systematiek=True),
]
