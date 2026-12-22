"""Inventarisregels van Midden-Oosten en Azië (#233)."""
from synoptikon.importers import bronnen_wereld

GEEN_BRON = ("IQ", "YE", "KP", "TL", "BT")
GEPLAND = ("IR",)
ONBEKEND_MET_REDEN = ("SY", "LY", "AF", "MM", "LA", "BN", "MV")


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


def test_nagekeken_maar_nog_onbekend_heeft_reden():
    inv = bronnen_wereld.per_code()
    for c in ONBEKEND_MET_REDEN:
        s = inv[c]
        assert bronnen_wereld.status(s) == "onbekend", c
        assert s.bron and s.reden and "22-12-2026" in s.reden, c
