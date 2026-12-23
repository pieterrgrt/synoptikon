"""HR: Narodne-novine-parser met offline fixtures, register en bron (#182)."""
from pathlib import Path

from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, narodne, register, store
from synoptikon.models import Wettekst
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_parse_zmpp_pad_en_geen_overerfde_titel():
    g = narodne.parse((FIX / "hr_zmpp_kort.html").read_bytes(), "2017/101/2319")
    assert (g.wet_id, g.versie, g.stijl) == ("sluzbeni/2017/101/2319", "NN 101/2017", "Art")
    assert [a.nummer for a in g.artikelen] == ["1", "14", "19", "74"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Polje primjene" and per["1"].pad == "DIO PRVI OPĆE ODREDBE"
    assert per["14"].pad == "DIO DRUGI MJERODAVNO PRAVO › POGLAVLJE II. PRAVO OSOBNOG STATUSA › ODJELJAK 1. FIZIČKE OSOBE"
    assert per["19"].opschrift is None  # niet de titel van artikel 14 erven
    assert per["74"].pad == "DIO PETI POSEBNE ODREDBE"
    assert "Predsjednica" not in per["74"].tekst


def test_parse_zoo_gesplitste_koppen_en_afwijkende_markeringen():
    g = narodne.parse((FIX / "hr_zoo_kort.html").read_bytes(), "2005/35/707")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "184", "185.a"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Cilj i sadržaj zakona"
    assert per["1"].pad == "Dio prvi · OPĆI DIO › Glava I. · OSNOVNA NAČELA"
    assert per["184"].pad.endswith("Glava II. · ZAKAŠNJENJE")
    assert per["185.a"].tekst.startswith("Toegevoegd artikel")


def test_parse_zpp_notities_status_en_bijlage():
    g = narodne.parse((FIX / "hr_zpp_kort.html").read_bytes(), "2011/148/2993")
    assert [a.nummer for a in g.artikelen] == ["1", "34.a", "38", "512"]
    per = {a.nummer: a for a in g.artikelen}
    assert "izmijenjen" not in per["1"].tekst
    assert per["38"].tekst == "brisan"
    assert per["512"].tekst == "Ovaj Zakon stupa na snagu 1. srpnja 1977."
    assert all("bijlage" not in a.tekst for a in g.artikelen)


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "HR"))
        s.commit()
    g = narodne.parse((FIX / "hr_zmpp_kort.html").read_bytes(), "2017/101/2319")
    with database.session() as s:
        w = store.sla_op(s, "HR", g, wet="ZMPP")
        assert (w.stelsel_code, w.aantal, len(w.artikelen)) == ("HR", 4, 4)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "HR"))
        s.commit()


def test_register_bron_inventaris_en_dekking_hr():
    hr = [w for w in register.WETTEN if w.stelsel == "HR"]
    assert len(hr) == 6 and all(w.importer == "narodne" for w in hr)
    assert {w.id for w in hr} == {
        "sluzbeni/2005/35/707", "sluzbeni/2010/85/2422", "sluzbeni/2011/152/3144",
        "sluzbeni/2022/19/203", "sluzbeni/2011/148/2993", "sluzbeni/2017/101/2319",
    }
    assert next(w for w in hr if w.wet is None).titel == "Zakon o obveznim odnosima"
    bron = gegevensbronnen.van("https://narodne-novine.nn.hr/eli/sluzbeni/2017/101/2319")
    assert bron is not None and bron.stelsel == "HR" and bron.hergebruik == "onbekend"
    inv = bronnen_wereld.per_code()["HR"]
    assert bronnen_wereld.status(inv) == "importer" and "niet" in inv.reden
    assert dekking._selectie("HR").methode == "selectie" and len(dekking._selectie("HR").officieel) == 6


def test_kroatische_verwijzingen():
    # Servië kort zijn verbintenissenwet ook ZOO af (#316): beide stelsels
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 1 ZOO")] == [("HR", "1", None), ("RS", "1", None)]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 71.a ZMPP")] == [("HR", "71.a", "ZMPP")]
