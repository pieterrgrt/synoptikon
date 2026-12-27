"""`wetboek.knoop_id` rekent één artikel uit en moet dezelfde knoop geven als de volledige plaatsing van het stelsel (#489)."""
from synoptikon import db as database
from synoptikon.models import Wettekst, WettekstArtikel
from synoptikon.services import wetboek


def test_knoop_id_komt_overeen_met_de_plaatsing():
    with database.session() as s:
        w = Wettekst(stelsel_code="NL", wet_id="test-knoop-id", wet=None, titel="Testwet", versie="2026-01-01", kern=True)
        s.add(w)
        s.flush()
        for i, nr in enumerate(["3:5", "5:2", "999:1"]):
            s.add(WettekstArtikel(wettekst_id=w.id, nummer=nr, tekst="x", volgorde=i))
        s.flush()
        pl = wetboek.plaatsing(s, "NL")
        gevonden = 0
        for nr in ("3:5", "5:2", "999:1"):
            verwacht = next((k for k, paren in pl.direct.items() if (w.id, nr) in paren), None)
            assert wetboek.knoop_id(s, w, nr) == verwacht
            gevonden += verwacht is not None
        assert gevonden >= 1  # 3:5 en 5:2 horen in de systematiek van het BW
        assert wetboek.knoop_id(s, w, "999:1") is None
        s.rollback()
