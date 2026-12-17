"""ES: dekkingsmeting tegen de geldende staatswetten uit de BOE legislación consolidada."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import boe_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_wetten_filtert_en_pagineert():
    lijst = json.loads((FIX / "boe_lijst.json").read_text())
    gezien = []

    def haal(offset):
        gezien.append(offset)
        return lijst

    assert boe_register.geldende_wetten(haal, limit=10) == {"BOE-A-1978-31229", "BOE-A-1889-4763", "BOE-A-2000-323"}
    assert gezien == [0]


def test_geldende_wetten_stopt_na_korte_pagina():
    lijst = json.loads((FIX / "boe_lijst.json").read_text())
    data = lijst["data"]
    paginas = {
        0: {"status": lijst["status"], "data": data[:3]},
        3: {"status": lijst["status"], "data": data[-2:]},
    }
    gezien = []

    def haal(offset):
        gezien.append(offset)
        return paginas[offset]

    assert boe_register.geldende_wetten(haal, limit=3) == {"BOE-A-1978-31229", "BOE-A-1889-4763", "BOE-A-2000-323"}
    assert gezien == [0, 3]


def test_dekking_es_tegen_register(monkeypatch):
    monkeypatch.setattr(boe_register, "geldende_wetten", lambda: {"BOE-A-1978-31229", "BOE-A-1889-4763"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"BOE-A-1978-31229"})
    with session() as s:
        r = dekking.meet(s, "ES")
        assert r.methode == "register"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["BOE-A-1889-4763"]
        s.rollback()
