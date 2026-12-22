"""GG: Guernsey als geen_bron, want Guernsey Legal Resources blokkeert met Cloudflare (#216)."""
from synoptikon.importers import bronnen_wereld, register
from synoptikon.services import dekking


def test_gg_is_geen_bron_met_reden():
    inv = bronnen_wereld.per_code()["GG"]
    assert bronnen_wereld.status(inv) == "geen_bron"
    assert "Guernsey Legal Resources" in inv.bron and "Cloudflare" in inv.reden and "22-12-2026" in inv.reden
    assert not [w for w in register.WETTEN if w.stelsel == "GG"]
    m = dekking._geen_bron("GG")
    assert (m.methode, m.officieel, m.reden) == ("geen_bron", set(), inv.reden)
