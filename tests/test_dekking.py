"""Dekking: officieel register tegenover wat er in Synoptikon staat."""
import json

from synoptikon.db import session
from synoptikon.importers import register
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.models import Dekking
from synoptikon.services import dekking
from synoptikon.services.dekking import Meting


def test_wet_id_zoals_de_importer_het_opslaat():
    def w(importer, id):
        return register.Wet("XX", None, importer, id, "t")
    assert _wet_id(w("gii", "BGB")) == "bgb"
    assert _wet_id(w("fedlex", "cc/24/233_245_233")) == "eli/cc/24/233_245_233"
    assert _wet_id(w("riksdagen", "1915:218")) == "sfs-1915-218"
    assert _wet_id(w("riksdagen", "sfs-1915-218")) == "sfs-1915-218"
    assert _wet_id(w("bwb", "BWBR0005291")) == "BWBR0005291"


def test_meten_tegen_een_register(monkeypatch, client):
    echt = ["BWBR0000001", "BWBR0000002", "BWBR0000003"]
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: set(echt) | {"BWBR0000004-niet-in-register"})
    with session() as s:
        monkeypatch.setitem(dekking.REGISTERS, "NL", lambda db: Meting("register", "test", set(echt) | {"BWBR9999999"}))
        r = dekking.meet(s, "NL")
        s.commit()
        assert (r.totaal, r.aanwezig, r.procent) == (4, 3, 75.0)
        assert json.loads(r.ontbrekend) == ["BWBR9999999"]
    html = client.get("/dekking").text
    assert "75.0<small>&nbsp;%</small>" in html and "BWBR9999999" in html  # getal en teken blijven bij elkaar (#68)
    assert "75.0" in client.get("/stelsels").text


def test_fout_bij_meten_houdt_oude_cijfers(monkeypatch):
    def kapot(db):
        raise OSError("bron weg")
    monkeypatch.setitem(dekking.REGISTERS, "DE", kapot)
    with session() as s:
        s.merge(Dekking(stelsel_code="DE", methode="register", totaal=10, aanwezig=9))
        s.commit()
        r = dekking.meet(s, "DE")
        assert r.fout and "bron weg" in r.fout and (r.totaal, r.aanwezig) == (10, 9)


def test_zonder_register_eigen_selectie():
    with session() as s:
        r = dekking.meet(s, "IT")
        assert r.methode == "selectie"


def test_honderd_procent_alleen_als_er_niets_ontbreekt():
    def p(aanwezig, totaal):
        return Dekking(stelsel_code="XX", methode="register", aanwezig=aanwezig, totaal=totaal).procent
    assert p(2149, 2150) == 99.9
    assert p(76, 76) == 100.0
    assert p(0, 0) is None


def test_raster_volledig_en_zonder_bron(client):
    with session() as s:
        s.merge(Dekking(stelsel_code="FR", methode="register", totaal=76, aanwezig=76))
        s.merge(Dekking(stelsel_code="NL", methode="register", totaal=2150, aanwezig=2149))
        s.merge(Dekking(stelsel_code="PL", methode="selectie", totaal=0, aanwezig=0))
        s.commit()
    html = client.get("/dekking").text
    assert 'class="dekking-cel dekking-vol" href="#dekking-FR"' in html
    assert 'class="dekking-cel" href="#dekking-NL"' in html
    assert 'class="dekking-cel dekking-geen" href="#dekking-PL"' in html
    assert "0 / 0" not in html


def test_regeling_met_alleen_een_titel_telt_niet_mee(monkeypatch):
    from synoptikon.importers import gii
    from synoptikon.models import ZonderTekst

    monkeypatch.setattr(gii, "toc", lambda c=None: [("A", "A_2026"), ("B", "b"), ("C", "c")])
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"a_2026"})
    with session() as s:
        s.merge(ZonderTekst(stelsel_code="DE", wet_id="b", titel="B"))
        s.flush()
        r = dekking.meet(s, "DE")
        assert (r.totaal, r.aanwezig, json.loads(r.ontbrekend)) == (2, 1, ["c"])
        assert "1 met alleen een titel" in r.bron
        s.rollback()


def test_eu_alleen_scan_telt_niet_mee():
    from synoptikon.models import EuHandeling, ZonderTekst
    from synoptikon.services import dekking
    with session() as s:
        s.add(EuHandeling(celex="31962R9999", soort="verordening", variant="basis", titel="scan"))
        s.merge(ZonderTekst(stelsel_code="EU", wet_id="31962R9999", titel="scan"))
        s.flush()
        m = dekking._eu(s)
        assert "31962R9999" not in m.officieel and "1 die er alleen als scan zijn" in m.bron
        s.rollback()
