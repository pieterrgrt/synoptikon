"""GE: Matsne (Burgerlijk Wetboek e.a., fixture zonder netwerk) (#239)."""
from pathlib import Path

from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, matsne, register, store
from synoptikon.models import Profiel, Stelsel, Wettekst
from synoptikon.services import dekking, gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _parse():
    return matsne.parse((FIX / "ge_sk_kort.html").read_bytes(), "31702")


def test_sk_artikelen_nummers_en_koppen():
    g = _parse()
    assert (g.ruw_extensie, g.bron_url) == ("html", "https://matsne.gov.ge/ka/document/view/31702")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "18^1", "33^1", "11"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "ცნება. მოქმედების სფერო"
    assert per["1"].pad == "წიგნი პირველი. სამოქალაქო კოდექსის ზოგადი დებულებანი › შესავალი დებულებანი"
    assert per["2"].tekst.startswith("1. სამოქალაქო კოდექსი") and len(per["2"].tekst.split("\n\n")) >= 2
    assert per["33^1"].tekst == "(ამოღებულია)"
    assert per["11"].pad.endswith("კარი პირველი. პირები › თავი პირველი. ფიზიკური პირები")


def test_wijzigingsnoten_vallen_weg_en_geven_de_versie():
    g = _parse()
    assert not any("სსმ I" in a.tekst for a in g.artikelen)
    assert g.versie == "2009-11-19"


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "GE"))
        s.commit()
    with database.session() as s:
        w = store.sla_op(s, "GE", _parse())
        assert (w.stelsel_code, w.aantal, len(w.artikelen)) == ("GE", 6, 6)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "GE"))
        s.commit()


def test_register_bron_inventaris_en_dekking_ge():
    ge = [w for w in register.WETTEN if w.stelsel == "GE"]
    assert [(w.wet, w.importer, w.id) for w in ge] == [
        (None, "matsne", "31702"), ("Const", "matsne", "30346"), ("CPC", "matsne", "29962"),
        ("CrC", "matsne", "16426"), ("AAC", "matsne", "16270")]
    bron = gegevensbronnen.van("https://matsne.gov.ge/ka/document/view/31702")
    assert bron is not None and bron.stelsel == "GE" and bron.hergebruik == "onbekend"
    inv = bronnen_wereld.per_code()["GE"]
    assert bronnen_wereld.status(inv) == "importer" and "Crawl-delay 10" in inv.reden and "22-12-2026" in inv.reden
    assert dekking._selectie("GE").methode == "selectie" and len(dekking._selectie("GE").officieel) == 5


def test_ge_staat_in_stelsels_en_in_geen_profiel():
    with database.session() as s:
        assert s.get(Stelsel, "GE") is not None
        for p in s.scalars(select(Profiel)):
            assert "GE" not in (p.stelsels or "").split(",")


def test_georgische_verwijzing():
    assert ("GE", "18^1", "CPC") in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 18^1 CPC")]
    assert ("GE", "5", "Const") in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 5 Const")]
