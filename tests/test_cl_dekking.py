"""CL: dekkingsmeting tegen de geldende wetten uit de zoekdienst van LeyChile."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import afbakening, leychile_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_wetten_pagineert():
    paginas = {
        ("Ley", 1): json.loads((FIX / "leychile_zoek_p1.json").read_text()),
        ("Ley", 2): json.loads((FIX / "leychile_zoek_p2.json").read_text()),
    }
    gezien = []

    def haal(soort, pagina):
        gezien.append((soort, pagina))
        return paginas.get((soort, pagina), [[], {"totalitems": 0}, {}])

    assert leychile_register.geldende_wetten(haal, per_pagina=3, soorten=("Ley",)) == {
        "61438", "1984", "1974", "172986", "22740",
    }
    assert gezien == [("Ley", 1), ("Ley", 2)]


def test_dekking_cl_tegen_register(monkeypatch):
    monkeypatch.setattr(leychile_register, "_wetten", lambda *a: {
        "61438": ("Establece normas sobre protección de los derechos de los consumidores", 1997), "1984": ("Código Penal", 1874),
        "9": ("Modifica la ley Nº 19.496", 2004)})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"61438"})
    with session() as s:
        r = dekking.meet(s, "CL")
        assert r.methode == "register"
        assert r.bron.startswith("LeyChile (BCN, zoekdienst): geldende Ley, Código") and "(1 buiten de telling)" in r.bron
        assert (r.totaal, r.aanwezig) == (2 + len(afbakening.ERBIJ["CL"]), 1)
        assert set(json.loads(r.ontbrekend)) == {"1984", *afbakening.ERBIJ["CL"]}
        s.rollback()
