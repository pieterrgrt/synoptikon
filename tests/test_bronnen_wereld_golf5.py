"""Inventarisregels van PH, MY, TH, VN, PK, LK, BD, MX, AR en CO (#211, #202)."""
from synoptikon.importers import bronnen_wereld

GEPLAND = ()
GEEN_BRON = ("TH", "VN", "PK", "LK", "MX", "AR", "CO")  # MY en BD: zie tests/test_ph.py (#247)


def test_gepland_met_bron_en_reden():
    inv = bronnen_wereld.per_code()
    for c in GEPLAND:
        s = inv[c]
        assert bronnen_wereld.status(s) == "gepland" and s.bron and "21-12-2026" in s.reden


def test_geen_bron_met_gecontroleerde_reden():
    inv = bronnen_wereld.per_code()
    for c in GEEN_BRON:
        s = inv[c]
        assert bronnen_wereld.status(s) == "geen_bron" and s.bron and "21-12-2026" in s.reden
