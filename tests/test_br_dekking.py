"""BR: dekkingsmeting tegen de geldende federale leis, leis complementares en decreto-leis in Normas.leg.br."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import normasleg_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_wetten_pagineert_en_filtert():
    paginas = {
        0: json.loads((FIX / "normasleg_catalogo_p1.json").read_text()),
        1: json.loads((FIX / "normasleg_catalogo_p2.json").read_text()),
    }
    gezien = []

    def haal(begin, eind, pagina):
        gezien.append((begin, eind, pagina))
        return paginas[pagina]

    assert normasleg_register.geldende_wetten(haal, per_pagina=3, van_jaar=2000, tot_jaar=2000) == {
        "urn:lex:br:federal:lei:2002-01-10;10406",
        "urn:lex:br:federal:decreto.lei:1942-09-04;4657",
        "urn:lex:br:federal:lei.complementar:1985-05-07;71",
    }
    assert gezien == [(2000, 2000, 0), (2000, 2000, 1)]


def test_dekking_br_tegen_register(monkeypatch):
    monkeypatch.setattr(normasleg_register, "geldende_wetten", lambda: {
        "urn:lex:br:federal:lei:2002-01-10;10406",
        "urn:lex:br:federal:lei:1990-09-11;8078",
    })
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"urn:lex:br:federal:lei:2002-01-10;10406"})
    with session() as s:
        r = dekking.meet(s, "BR")
        assert r.methode == "register"
        assert r.bron == ("Normas.leg.br / SIGEN (Congresso Nacional): geldende federale leis, leis complementares en "
                          "decretos-leis, zonder ingetrokken")
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["urn:lex:br:federal:lei:1990-09-11;8078"]
        s.rollback()
