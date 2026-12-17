"""CZ: dekkingsmeting tegen de geldende zákony uit de open data van e-Sbírka."""
from datetime import date
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import esbirka_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_zakony_filtert_op_soort_status_en_titel():
    data = (FIX / "esbirka_metadata.json.gz").read_bytes()
    assert esbirka_register.geldende_zakony(data, peildatum=date(2026, 12, 17)) == {
        "sb/1993/1", "sb/2012/89", "sb/2020/7",
    }


def test_dekking_cz_tegen_register(monkeypatch):
    monkeypatch.setattr(esbirka_register, "geldende_zakony", lambda: {"sb/1993/1", "sb/2012/89", "sb/2020/7"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"sb/2012/89"})
    with session() as s:
        r = dekking.meet(s, "CZ")
        assert r.methode == "register"
        assert r.bron == "e-Sbírka (open data): geldende zákony en de Ústava, zonder wijzigingswetten"
        assert (r.totaal, r.aanwezig) == (3, 1)
        s.rollback()
