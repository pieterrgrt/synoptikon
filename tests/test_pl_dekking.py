"""PL: dekkingsmeting tegen de geldende ustawy in de Dziennik Ustaw (ELI-API van de Sejm)."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import sejm_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_ustawy_pagineert_en_filtert():
    pagina_s = {
        0: json.loads((FIX / "sejm_ustawy_p1.json").read_text()),
        3: json.loads((FIX / "sejm_ustawy_p2.json").read_text()),
    }
    gezien = []

    def haal(offset):
        gezien.append(offset)
        return pagina_s[offset]

    assert sejm_register.geldende_ustawy(haal, limit=3) == {"DU/1997/483", "DU/1964/93"}
    assert gezien == [0, 3]


def test_dekking_pl_tegen_register(monkeypatch):
    monkeypatch.setattr(sejm_register, "geldende_ustawy", lambda: {"DU/1997/483", "DU/1964/93"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"DU/1997/483"})
    with session() as s:
        r = dekking.meet(s, "PL")
        assert r.methode == "register"
        assert r.bron == ("ELI-API van de Sejm: geldende ustawy in de Dziennik Ustaw "
                          "(zonder wijzigings- en ratificatiewetten)")
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["DU/1964/93"]
        s.rollback()
