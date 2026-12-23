"""BR: dekkingsmeting tegen de geldende federale leis, leis complementares en decreto-leis in Normas.leg.br."""
import json
from collections import Counter
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import normasleg_register
from synoptikon.importers.afbakening import Selectie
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
    monkeypatch.setattr(normasleg_register, "afgebakend", lambda: Selectie({
        "urn:lex:br:federal:lei:2002-01-10;10406",
        "urn:lex:br:federal:lei:1990-09-11;8078",
    }, Counter({"wijzigingswet": 5503})))
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"urn:lex:br:federal:lei:2002-01-10;10406"})
    with session() as s:
        r = dekking.meet(s, "BR")
        assert r.methode == "register"
        assert r.bron.startswith("Normas.leg.br / SIGEN") and r.bron.endswith("(5.503 buiten de telling)")
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["urn:lex:br:federal:lei:1990-09-11;8078"]
        s.rollback()


def test_afgebakend_filtert_op_ementa_en_jaar():
    def hit(urn, ementa):
        return {"content": {"urn": urn, "ementa": ementa}}

    def haal(begin, eind, pagina):
        return {"totalHits": 3, "searchHits": [
            hit("urn:lex:br:federal:lei:2016-12-29;13413", "Altera a Lei nº 5.700."),
            hit("urn:lex:br:federal:decreto.lei:1940-01-01;1", "Dispõe sobre o comércio de ovos."),
            hit("urn:lex:br:federal:lei:1991-10-18;8245", "Dispõe sobre as locações dos imóveis urbanos."),
        ]}

    sel = normasleg_register.afgebakend(haal, van_jaar=2000, tot_jaar=2000)
    assert "urn:lex:br:federal:lei:1991-10-18;8245" in sel.binnen
    assert "urn:lex:br:federal:lei:2018-10-08;13726" in sel.binnen  # uit ERBIJ
    assert sel.redenen == {"wijzigingswet": 1, "van vóór de jaargrens, geen kernonderwerp": 1}
