"""ZA: beschikbare geconsolideerde kernwetten van justice.gov.za (#75).

Alleen titels die op 17-12-2026 daadwerkelijk op de Justice-index stonden en
waarvan de directe pdf een tekstlaag en `as amended by` bleek te hebben.
Consumer Protection Act 68/2008, Electronic Communications and Transactions Act
25/2002 en Children's Act 38/2005 ontbraken op die index en staan hier dus niet.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("ZA", "Constitution 1996", "za", "1996-108",
        "Constitution of the Republic of South Africa, 1996", systematiek=True),
    Wet("ZA", "Companies Act 2008", "za", "2008-071", "Companies Act 71 of 2008", systematiek=True),
    Wet("ZA", "POPIA", "za", "2013-004", "Protection of Personal Information Act 4 of 2013", systematiek=True),
    Wet("ZA", "Arbitration Act 1965", "za", "1965-042", "Arbitration Act 42 of 1965", systematiek=True),
    Wet("ZA", "Prescription Act 1969", "za", "1969-068", "Prescription Act 68 of 1969", systematiek=True),
]
