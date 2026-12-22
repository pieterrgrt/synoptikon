"""MO: Macau als geen_bron, want het Boletim Oficial weigert de wettekstpaden (#216)."""
from synoptikon.importers import bronnen_wereld, register
from synoptikon.services import dekking


def test_mo_is_geen_bron_met_reden():
    inv = bronnen_wereld.per_code()["MO"]
    assert bronnen_wereld.status(inv) == "geen_bron"
    assert "Boletim Oficial" in inv.bron and "403" in inv.reden and "22-12-2026" in inv.reden
    assert not [w for w in register.WETTEN if w.stelsel == "MO"]
    m = dekking._geen_bron("MO")
    assert (m.methode, m.officieel, m.reden) == ("geen_bron", set(), inv.reden)
