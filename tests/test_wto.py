"""WTO (#119): importer van wto.org legal texts, registerregels en dekking."""
from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def test_wto_tbt_drie_artikelen_met_opschrift_en_pad():
    from synoptikon.importers import wto

    g = wto.parse((FIX / "wto_tbt.html").read_bytes(), "tbt")
    assert g.titel == "Agreement on Technical Barriers to Trade"
    assert (g.versie, g.stijl, g.ruw_extensie) == ("1994-04-15", "Art", "html")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    a = next(a for a in g.artikelen if a.nummer == "2")
    assert a.opschrift.startswith("Preparation, Adoption and Application")
    assert "2.1" in a.tekst and "no less favourable" in a.tekst
    assert a.pad == "TECHNICAL REGULATIONS AND STANDARDS"
    assert all("Articles:" not in x.tekst for x in g.artikelen)


def test_wto_gatt47_romeins_nummer_en_tabeltekst():
    from synoptikon.importers import wto

    g = wto.parse((FIX / "wto_gatt47.html").read_bytes(), "gatt47")
    assert g.versie == "1947-10-30"
    assert [a.nummer for a in g.artikelen] == ["I", "II"]
    a = next(a for a in g.artikelen if a.nummer == "II")
    assert a.opschrift == "Schedules of Concessions"
    assert "Each contracting party shall accord to the commerce" in a.tekst
    assert "1. (a)" in a.tekst
    assert all("Articles:" not in x.tekst for x in g.artikelen)


def test_wto_register_zeventien_regels():
    from synoptikon.importers import register

    regels = [w for w in register.WETTEN if w.stelsel == "WTO"]
    assert len(regels) == 17
    assert sum(1 for w in regels if w.wet is None) == 1
    assert {"GATT", "TBT", "GATS", "GPA"} <= {w.wet for w in regels}
    assert all(w.importer == "wto" for w in regels)


def test_wto_dekking_met_register():
    from synoptikon.db import session
    from synoptikon.services import dekking

    with session() as s:
        r = dekking.meet(s, "WTO")
        assert (r.methode, r.totaal) == ("register", 17)
        assert "zonder TRIPS" in r.bron
        s.rollback()


def test_wto_bron_en_inventaris():
    from synoptikon.importers import bronnen_wereld
    from synoptikon.services import gegevensbronnen

    b = gegevensbronnen.van("https://www.wto.org/english/docs_e/legal_e/tbt_e.htm")
    assert b is not None and (b.stelsel, b.hergebruik) == ("WTO", "onbekend")
    s = bronnen_wereld.per_code()["WTO"]
    assert bronnen_wereld.status(s) == "importer" and s.bron == "wto.org legal texts"
