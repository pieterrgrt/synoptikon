"""QC: dekkingsmeting tegen de geldende wetten in het statusbestand van Données Québec."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import quebec_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_wetten_leest_status_j():
    status = (FIX / "quebec_status.txt").read_text()
    assert quebec_register.geldende_wetten(status) == {"CCQ-1991", "C-25.01", "P-40.1", "C-12"}
    assert quebec_register.geldende_wetten(status.encode("utf-8-sig")) == {"CCQ-1991", "C-25.01", "P-40.1", "C-12"}


def test_dekking_qc_tegen_register(monkeypatch):
    monkeypatch.setattr(quebec_register, "geldende_wetten", lambda: {"CCQ-1991", "C-25.01", "P-40.1", "C-12"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"CCQ-1991", "P-40.1"})
    with session() as s:
        r = dekking.meet(s, "QC")
        assert r.methode == "register"
        assert r.bron == ("Données Québec (ministère de la Justice): Statutes_FR_Status.txt, geldende wetten "
                          "(À jour, J), zonder abrogées en remplacées")
        assert (r.totaal, r.aanwezig) == (4, 2)
        assert json.loads(r.ontbrekend) == ["C-12", "C-25.01"]
        s.rollback()
