"""SI: stelsel gepland; PISRS gaf eerst HTTP 407 en is sinds 22-12-2026 bereikbaar (#181, #62)."""
from sqlalchemy import select

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, register
from synoptikon.models import Profiel, Stelsel
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import herken


def test_si_staat_in_stelsels_en_in_geen_profiel():
    with session() as s:
        assert s.get(Stelsel, "SI") is not None
        for p in s.scalars(select(Profiel)):
            assert "SI" not in (p.stelsels or "").split(",")


def test_si_is_gepland_met_reden():
    inv = bronnen_wereld.per_code()["SI"]
    assert inv.status == "gepland"
    assert "407" in inv.reden and "22-12-2026" in inv.reden
    assert not [w for w in register.WETTEN if w.stelsel == "SI"]
    with session() as s:
        r = dekking.meet(s, "SI")
        assert (r.methode, r.procent) == ("geen_bron", None)
        assert "407" in r.reden
        s.rollback()


def test_si_bronregel_en_citeerwijze():
    bron = gegevensbronnen.van("https://pisrs.si/Pis.web/pregledPredpisa?id=OZ1")
    assert bron is not None and bron.stelsel == "SI" and bron.hergebruik == "onbekend"
    # OZ is ook de Tsjechische Občanský zákoník; zoals bij andere gedeelde afkortingen zijn beide geldig.
    assert ("SI", "5", None) in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 5 OZ")]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 10 ZVPot")] == [("SI", "10", "ZVPot")]
