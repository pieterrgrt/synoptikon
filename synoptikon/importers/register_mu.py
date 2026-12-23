"""Registerregels voor Mauritius (#313): Engelstalige pdf's met tekstlaag (importer `enwet`).

National Assembly (mauritiusassembly.govmu.org; geen robots.txt, disclaimer zonder verbod op hergebruik): wetten
zoals aangenomen, niet geconsolideerd. Financial Services Commission (fscmauritius.org; robots.txt sluit alleen
/umbraco/ en zoeken uit): de geconsolideerde Companies Act. De grondwet (lege pagina bij het parlement), het Code
civil mauricien (alleen wijzigingswetten) en de Insolvency Act 2009 (pdf met onleesbare tekstlaag) ontbreken (23-12-2026).
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("MU", afk, "enwet", i, t, systematiek=True) for afk, i, t in [
        ("MCA", "mu-companies", "Companies Act 2001 (Mauritius)"),
        ("MDPA", "mu-data-protection", "Data Protection Act 2017 (Mauritius)"),
        ("MWRA", "mu-workers-rights", "Workers' Rights Act 2019 (Mauritius)"),
    ]
]
