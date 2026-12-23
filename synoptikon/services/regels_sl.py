"""Citeerregels voor Sierra Leone (#313), bv. `s. 3 SlCon`."""
from __future__ import annotations

from .artikelen import Regels

REGELS = {
    "SL": Regels(
        None,
        ("SlCon", "SlCPA", "SlBA"),
        nummer=r"\d+[A-Z]{0,2}",
        namen={
            "SlCon": "Constitution of Sierra Leone, 1991",
            "SlCPA": "Consumer Protection Act, 2020 (Sierra Leone)",
            "SlBA": "Bankruptcy Act, 2009 (Sierra Leone)",
        },
    ),
}
