"""IM: Man als geen_bron, want legislation.gov.im geeft een captcha-challenge (#216)."""
from synoptikon.importers import bronnen_wereld, register
from synoptikon.services import dekking


def test_im_is_geen_bron_met_reden():
    inv = bronnen_wereld.per_code()["IM"]
    assert bronnen_wereld.status(inv) == "geen_bron"
    assert "legislation.gov.im" in inv.bron and "captcha" in inv.reden and "22-12-2026" in inv.reden
    assert not [w for w in register.WETTEN if w.stelsel == "IM"]
    m = dekking._geen_bron("IM")
    assert (m.methode, m.officieel, m.reden) == ("geen_bron", set(), inv.reden)
