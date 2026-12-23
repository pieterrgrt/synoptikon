"""Register van wetten van de Caribische staten (#260). Bronnen:

* BS: laws.bahamas.gov.bs (Office of the Attorney General), herziene wetten als pdf; alleen niet-commercieel gebruik,
  met vermelding van bron en auteursrecht (23-12-2026). De grondwet staat niet in de lijst van wetten; de Consumer
  Protection Act, 2023 is een scan zonder tekstlaag; de procesregels
  (Supreme Court Rules) zijn geen wet en staan er niet bij, wel de Supreme Court Act.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    *[Wet("BS", afk, "legbs", i, t, systematiek=True) for afk, i, t in [
        ("SGA", "S-1904-0037", "Sale of Goods Act (Ch. 337, Bahamas)"),
        ("LA", "L-1995-0009", "Limitation Act (Ch. 83, Bahamas)"),
        ("CA", "C-1992-0018", "Companies Act (Ch. 308, Bahamas)"),
        ("SCA", "S-1996-0015", "Supreme Court Act (Ch. 53, Bahamas)"),
        ("SOF", "S-1830-0008", "Statute of Frauds (Bahamas) Act (Ch. 155, Bahamas)"),
        ("UTCCA", "U-2006-0001", "Unfair Terms in Consumer Contracts Act (Ch. 337B, Bahamas)"),
        ("ECTA", "E-2003-0004", "Electronic Communications and Transactions Act (Ch. 337A, Bahamas)"),
        ("EA", "E-2001-0027", "Employment Act (Ch. 321A, Bahamas)"),
        ("CNA", "C-1961-0021", "Contributory Negligence Act (Ch. 75, Bahamas)"),
        ("FAA", "F-1976-0025", "Fatal Accidents Act (Ch. 71, Bahamas)"),
        ("IGCA", "I-1976-0020", "Interpretation and General Clauses Act (Ch. 2, Bahamas)"),
    ]],
]
