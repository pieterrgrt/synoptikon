"""Registerregels voor Nigeria (#203). Bron: PLAC (tweede bron), zie `placng.py`; stand 31 december 2002.

Niet opgenomen omdat ze sinds 2002 vervangen zijn: CAMA (2020), Evidence Act (2011), Copyright Act (2022), Consumer
Protection Council Act (FCCPA 2018) en Arbitration and Conciliation Act (2023). De nieuwe teksten staan bij PLAC als scan of
niet; ook de grondwet van 1999 is een scan zonder tekstlaag. Van de Marriage Act, Matrimonial Causes Act en Criminal Code
haalt de parser de secties nog niet volledig uit de pdf.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("NG", afk, "placng", id_, titel, systematiek=True) for afk, id_, titel in (
    ("InterpA", "sn-218", "Interpretation Act"),
    ("BEA", "sn-50", "Bills of Exchange Act"),
    ("LUA", "sn-228", "Land Use Act"),
    ("FJA", "sn-193", "Foreign Judgments (Reciprocal Enforcement) Act"),
    ("HPA", "H4.pdf", "Hire-Purchase Act"),
    ("SCPA", "S6.pdf", "Sheriffs and Civil Process Act"),
    ("PDA", "P2.pdf", "Patents and Designs Act"),
    ("TMA", "TRADE MARKS ACT.pdf", "Trade Marks Act"),
    ("LabA", "L1.pdf", "Labour Act"),
)]
