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
    assert "75.0 %" in html and "BWBR9999999" in html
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
