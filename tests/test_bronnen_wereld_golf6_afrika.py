"""Inventarisregels van zuidelijk en noordoostelijk Afrika (#231)."""
from synoptikon.importers import bronnen_wereld

GEEN_BRON = ("MZ", "BW", "MW", "LS", "SZ", "SD", "SS", "SO")
GEPLAND = ("MG", "MU", "SYC", "ET")  # AO (#317) en ZW (#318) hebben een importer; NA heeft sinds #312 een importer


def test_status_met_gecontroleerde_reden():
    inv = bronnen_wereld.per_code()
    for c in GEEN_BRON + GEPLAND:
        s = inv[c]
        assert bronnen_wereld.status(s) == ("gepland" if c in GEPLAND else "geen_bron"), c
        assert s.bron and s.reden and "22-12-2026" in s.reden, c
