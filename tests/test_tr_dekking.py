"""TR: dekkingsmeting tegen de geldende kanunlar op mevzuat.gov.tr."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import mevzuat_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_wetten_pagineert_en_maakt_id():
    paginas = {
        0: json.loads((FIX / "mevzuat_kanunlar_p1.json").read_text()),
        3: json.loads((FIX / "mevzuat_kanunlar_p2.json").read_text()),
    }
    gezien = []

    def haal(start, lengte):
        gezien.append(start)
        return paginas[start]

    assert mevzuat_register.geldende_wetten(haal, per_pagina=3) == {
        "4721", "6551", "1.3.6551", "0.1.22", "6098",
    }
    assert gezien == [0, 3]


def test_dekking_tr_tegen_register(monkeypatch):
    monkeypatch.setattr(mevzuat_register, "geldende_wetten", lambda: {"4721", "6098", "1.3.6551"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"4721"})
    with session() as s:
        r = dekking.meet(s, "TR")
        assert r.methode == "register"
        assert r.bron == "mevzuat.gov.tr: geldende kanunlar (Kanunlar-tab, zonder mülga)"
        assert (r.totaal, r.aanwezig) == (3, 1)
        assert json.loads(r.ontbrekend) == ["1.3.6551", "6098"]
        s.rollback()
