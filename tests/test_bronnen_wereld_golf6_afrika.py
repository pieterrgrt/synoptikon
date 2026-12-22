"""Inventarisregels van zuidelijk en noordoostelijk Afrika (#231)."""
from synoptikon.importers import bronnen_wereld

CODES = ("AO", "MZ", "ZW", "BW", "NA", "MW", "LS", "SZ", "MG", "MU", "SYC", "ET", "SD", "SS", "SO")


def test_geen_bron_met_gecontroleerde_reden():
    inv = bronnen_wereld.per_code()
    for c in CODES:
        s = inv[c]
        assert bronnen_wereld.status(s) == "geen_bron", c
        assert s.bron and s.reden and "22-12-2026" in s.reden, c
