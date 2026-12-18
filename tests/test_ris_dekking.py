"""AT: dekkingsmeting tegen de geldende Bundesgesetze (BG) en Bundesverfassungsgesetze (BVG) uit het RIS."""
import json
from datetime import date
from pathlib import Path

from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import Geparseerd, Artikel, bulk, ris, ris_register
from synoptikon.models import Wettekst
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def _pagina(naam: str) -> dict:
    return json.loads((FIX / naam).read_text(encoding="utf-8"))


def test_geldende_gesetze_pagineert_en_ontdubbelt():
    paginas = {
        ("BG", "1"): _pagina("ris_bundesrecht_bg_p1.json"),
        ("BG", "2"): _pagina("ris_bundesrecht_bg_p2.json"),
        ("BVG", "1"): _pagina("ris_bundesrecht_bvg.json"),
    }
    gezien = []

    def haal(params):
        gezien.append(dict(params))
        return paginas[(params["Typ"], params["Seitennummer"])]

    uit = ris_register.geldende_gesetze(haal, peildatum=date(2026, 12, 17))
    assert "10001622" in uit and "10000138" in uit and "10000200" in uit
    assert len(uit) == 63  # 60 unieke BG op pagina 1 + 1 nieuwe op pagina 2 + 2 unieke BVG
    assert [p["Typ"] for p in gezien] == ["BG", "BG", "BVG"]
    assert all(p["Applikation"] == "BrKons" and p["Fassung.FassungVom"] == "2026-12-17" for p in gezien)
    assert all(p["DokumenteProSeite"] == "OneHundred" for p in gezien)


def test_dekking_at_tegen_register(monkeypatch):
    monkeypatch.setattr(ris_register, "geldende_gesetze", lambda: {"10001622", "10000138"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"10001622"})
    with database.session() as s:
        r = dekking.meet(s, "AT")
        assert r.methode == "register"
        assert r.bron == "RIS (Bundesrecht konsolidiert): geldende Bundesgesetze (BG) en Bundesverfassungsgesetze (BVG)"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["10000138"]
        s.rollback()


def test_bulk_oostenrijk_met_limiet(monkeypatch):
    nr = "99000001"
    monkeypatch.setattr(ris_register, "geldende_gesetze", lambda: {nr, "99000002"})
    opgehaald = []

    def haal_op(wet_id, titel=None):
        opgehaald.append(wet_id)
        return Geparseerd(wet_id=wet_id, titel="Testbundesgesetz", versie="BGBl. I Nr. 1/2026",
                          bron_url=f"https://ris.bka.gv.at/{wet_id}", artikelen=[Artikel("1", "Test.")])

    monkeypatch.setattr(ris, "haal_op", haal_op)
    fabriek = database.session_factory()
    try:
        tel = bulk.oostenrijk(fabriek, limiet=1, melder=lambda _: None)
        assert tel == {"nieuw": 1, "overgeslagen": 0, "fout": 0}
        assert opgehaald == [nr]
        with database.session() as s:
            w = s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "AT", Wettekst.wet_id == nr)).one()
            assert w.kern is False and w.titel == "Testbundesgesetz"
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "AT", Wettekst.wet_id.like("9900000%")))
            s.commit()
