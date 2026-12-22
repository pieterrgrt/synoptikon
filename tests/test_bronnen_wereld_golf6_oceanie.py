"""Inventarisregels van Oceanië (#232)."""
from synoptikon.importers import bronnen_wereld

GEEN_BRON = ("FJ", "WS", "TO", "VU", "SB", "KI", "TV", "NR", "PW", "FM")
GEPLAND = ("PG", "MH")


def test_geen_bron_met_gecontroleerde_reden():
    inv = bronnen_wereld.per_code()
    for c in GEEN_BRON:
        s = inv[c]
        assert bronnen_wereld.status(s) == "geen_bron", c
        assert s.bron and s.reden and "22-12-2026" in s.reden, c


def test_gepland_met_bron_en_reden():
    inv = bronnen_wereld.per_code()
    for c in GEPLAND:
        s = inv[c]
        assert bronnen_wereld.status(s) == "gepland", c
        assert s.bron and s.reden and "22-12-2026" in s.reden, c
