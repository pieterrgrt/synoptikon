"""ID: dekkingsmeting tegen de geldende Undang-Undang uit de JSON-API van JDIH Setneg."""
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import setneg_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_uu_filtert():
    data = (FIX / "setneg_uu.json").read_bytes()
    assert setneg_register.geldende_uu(data) == {"uu/2023/1", "uu/2003/13", "uu/2026/28"}


def test_dekking_id_tegen_register(monkeypatch):
    monkeypatch.setattr(setneg_register, "geldende_uu", lambda: {"uu/2023/1", "uu/2003/13", "uu/2026/28"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"uu/2023/1"})
    with session() as s:
        r = dekking.meet(s, "ID")
        assert r.methode == "beste_bron"
        assert r.bron == "JDIH Setneg: geldende Undang-Undang sinds 1983, zonder wijzigings- en begrotingswetten"
        assert (r.totaal, r.aanwezig) == (3, 1)
        s.rollback()
