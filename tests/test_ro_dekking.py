"""RO: dekkingsmeting tegen de geldende legi, coduri en de Constituție uit het Portal Legislativ."""
import json
from pathlib import Path

import pytest

from synoptikon.db import session
from synoptikon.importers import legislatie_ro_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_legi_pagineert_en_filtert():
    paginas = {
        ("1", 1): (FIX / "ro_legi_p1.html").read_text(),
        ("1", 2): (FIX / "ro_legi_p2.html").read_text(),
    }
    gezien = []

    def haal(tip, pagina):
        gezien.append((tip, pagina))
        return paginas.get((tip, pagina), "")

    assert legislatie_ro_register.geldende_legi(haal, per_pagina=3, soorten={"1": "LEGE"}) == {
        "29352", "26418", "313844", "313853",
    }
    assert gezien == [("1", 1), ("1", 2)]


def test_dekking_ro_tegen_register(monkeypatch):
    monkeypatch.setattr(legislatie_ro_register, "geldende_legi", lambda: {"109884", "798"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"109884"})
    with session() as s:
        r = dekking.meet(s, "RO")
        assert r.methode == "register"
        assert r.bron == ("Portal Legislativ (legislatie.just.ro): geldende legi, coduri en de "
                          "Constituție, zonder de als ACT ABROGAT gemarkeerde")
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["798"]
        s.rollback()


def test_serverfout_op_eerste_pagina_stopt_met_fout(monkeypatch):
    monkeypatch.setattr(legislatie_ro_register, "_pagina", lambda *a, **k: None)
    with pytest.raises(RuntimeError):
        legislatie_ro_register.geldende_legi(soorten={"1": "LEGE"})
