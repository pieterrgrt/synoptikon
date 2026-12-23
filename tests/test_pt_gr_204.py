"""#204: bestaande PT/GR-importers, hun register en selectiedekking."""
from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, register
from synoptikon.services import dekking, gegevensbronnen


def test_pt_register_en_selectiedekking():
    wetten = [w for w in register.WETTEN if w.stelsel == "PT"]
    assert len(wetten) == 6 and all(w.importer == "pgdl" for w in wetten)
    assert {w.id for w in wetten} == {"775", "4", "524", "726", "1959", "109"}
    with session() as s:
        r = dekking.meet(s, "PT")
        assert r.methode == "selectie" and (r.totaal, r.aanwezig) == (6, 0)
        s.rollback()
    assert bronnen_wereld.status(bronnen_wereld.per_code()["PT"]) == "importer"


def test_gr_register_en_selectiedekking():
    wetten = [w for w in register.WETTEN if w.stelsel == "GR"]
    assert len(wetten) == 11 and all(w.importer == "lawspot" for w in wetten)
    assert next(w for w in wetten if w.wet is None).id == "astikos-kodikas"
    assert {w.wet for w in wetten} >= {"Συντ.", "ν. 2251/1994", "ν. 4548/2018", "ΕμπΝ"}
    with session() as s:
        r = dekking.meet(s, "GR")
        assert r.methode == "selectie" and (r.totaal, r.aanwezig) == (11, 0)
        s.rollback()
    assert bronnen_wereld.status(bronnen_wereld.per_code()["GR"]) == "importer"


def test_officiele_alternatieven_en_hun_grenzen_zijn_vastgelegd():
    gr = gegevensbronnen.van("https://api.et.gr/apiLAW/101/1946/2251/pdf")
    pt = gegevensbronnen.van("https://diariodarepublica.pt/dr/home")
    assert gr.hergebruik == "nee" and gr.geverifieerd and "geen geconsolideerde tekst" in gr.toelichting
    assert pt.stelsel == "PT" and "JavaScript" in pt.toelichting
