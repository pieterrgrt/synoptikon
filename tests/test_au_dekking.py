"""AU: dekkingsmeting tegen de geldende principal Acts uit het Federal Register of Legislation."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import legau_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_acts_pagineert_en_filtert():
    pagina_s = {
        0: json.loads((FIX / "legau_titles_p1.json").read_text()),
        3: json.loads((FIX / "legau_titles_p2.json").read_text()),
    }
    gezien = []

    def haal(skip):
        gezien.append(skip)
        return pagina_s[skip]

    assert legau_register.geldende_acts(haal, top=3) == {"C2024A00001", "C2024A00004"}
    assert gezien == [0, 3]


def test_dekking_au_tegen_register(monkeypatch):
    monkeypatch.setattr(legau_register, "geldende_acts", lambda: {"au1", "au2"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"au1"})
    with session() as s:
        r = dekking.meet(s, "AU")
        assert r.methode == "register"
        assert r.bron == "Federal Register of Legislation: geldende principal Acts (Commonwealth)"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["au2"]
        s.rollback()
