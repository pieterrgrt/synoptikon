"""Citeerregels voor de Caribische staten (#260): wetten met sections, geciteerd als `s 5 SGA`."""
from __future__ import annotations

from .artikelen import Regels

_BS = {
    "SGA": "Sale of Goods Act (Ch. 337, Bahamas)", "LA": "Limitation Act (Ch. 83, Bahamas)",
    "CA": "Companies Act (Ch. 308, Bahamas)",
    "SCA": "Supreme Court Act (Ch. 53, Bahamas)",
    "SOF": "Statute of Frauds (Bahamas) Act (Ch. 155, Bahamas)",
    "UTCCA": "Unfair Terms in Consumer Contracts Act (Ch. 337B, Bahamas)",
    "ECTA": "Electronic Communications and Transactions Act (Ch. 337A, Bahamas)",
    "EA": "Employment Act (Ch. 321A, Bahamas)",
    "CNA": "Contributory Negligence Act (Ch. 75, Bahamas)",
    "FAA": "Fatal Accidents Act (Ch. 71, Bahamas)",
    "IGCA": "Interpretation and General Clauses Act (Ch. 2, Bahamas)",
}

REGELS: dict[str, Regels] = {
    "BS": Regels(None, tuple(_BS), stijl="s", nummer=r"\d+[A-Z]?", namen=_BS),
}
