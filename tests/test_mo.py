"""MO: Macau als gepland; het Boletim Oficial geeft de tekst zonder www, maar www weigerde (#216, #62)."""
from synoptikon.importers import bronnen_wereld, register
from synoptikon.services import dekking


def test_mo_is_gepland_met_reden():
    inv = bronnen_wereld.per_code()["MO"]
    assert bronnen_wereld.status(inv) == "gepland"
    assert "Boletim Oficial" in inv.bron and "403" in inv.reden and "22-12-2026" in inv.reden
    assert not [w for w in register.WETTEN if w.stelsel == "MO"]
    m = dekking._geen_bron("MO")
    assert (m.methode, m.officieel, m.reden) == ("geen_bron", set(), f"gepland: {inv.reden}")
