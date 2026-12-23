"""Citeerregels voor Fiji (#317): secties, geciteerd als `s. 3 Sale of Goods Act 1979 (Fiji)`."""
from __future__ import annotations

from .artikelen import Regels

REGELS: dict[str, Regels] = {
    "FJ": Regels(
        None,
        ("CFJ", "SGA", "CCA", "FCCCA", "PLA", "LA", "CA"),
        stijl="s",
        nummer=r"\d+[A-Z]{0,3}",
        namen={"CFJ": "Constitution of the Republic of Fiji", "SGA": "Sale of Goods Act 1979 (Fiji)",
               "CCA": "Consumer Credit Act 1999 (Fiji)", "FCCCA": "Fijian Competition and Consumer Commission Act 2010",
               "PLA": "Property Law Act 1971 (Fiji)", "LA": "Limitation Act 1971 (Fiji)", "CA": "Companies Act 2015 (Fiji)"},
    ),
}
