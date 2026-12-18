"""IT: dekkingsmeting tegen de geldende leggi, decreti legislativi en Codici uit Normattiva Open Data."""
import json
from datetime import date
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import normattiva_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_wetten_pagineert_en_maakt_urn():
    pagina_s = {
        ("LEGGE", 1): json.loads((FIX / "normattiva_leggi_p1.json").read_text()),
        ("LEGGE", 2): json.loads((FIX / "normattiva_leggi_p2.json").read_text()),
        ("DECRETO LEGISLATIVO", 1): json.loads((FIX / "normattiva_decreti.json").read_text()),
    }
    gezien = []

    def haal(den, pagina):
        gezien.append((den, pagina))
        return pagina_s[(den, pagina)]

    assert normattiva_register.geldende_wetten(haal, peildatum=date(2026, 12, 17), per_pagina=2) == {
        "urn:nir:stato:legge:1868-09-03;4579",
        "urn:nir:stato:legge:1970-05-20;300",
        "urn:nir:stato:legge:1990-08-07;241",
        "urn:nir:stato:decreto.legislativo:2005-09-06;206",
        "urn:nir:stato:decreto.legislativo:2016-04-18;50",
    }
    assert gezien == [("LEGGE", 1), ("LEGGE", 2), ("DECRETO LEGISLATIVO", 1)]


def test_geldende_codici_uit_collectie_zip():
    data = (FIX / "normattiva_codici.zip").read_bytes()
    assert normattiva_register.geldende_codici(data) == {
        "urn:nir:stato:regio.decreto:1942-03-16;262",
        "urn:nir:stato:decreto.legislativo:2005-09-06;206",
        "urn:nir:stato:decreto.del.presidente.della.repubblica:1952-02-15;328",
    }


def test_geldende_atti_combineert(monkeypatch):
    monkeypatch.setattr(normattiva_register, "geldende_wetten", lambda *a, **k: {"urn:legge"})
    monkeypatch.setattr(normattiva_register, "geldende_codici", lambda *a, **k: {"urn:codice"})
    assert normattiva_register.geldende_atti() == {"urn:legge", "urn:codice"}


def test_dekking_it_tegen_register(monkeypatch):
    monkeypatch.setattr(normattiva_register, "geldende_atti", lambda: {
        "urn:nir:stato:legge:1970-05-20;300",
        "urn:nir:stato:decreto.legislativo:2005-09-06;206",
        "urn:nir:stato:regio.decreto:1942-03-16;262",
    })
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"urn:nir:stato:regio.decreto:1942-03-16;262"})
    with session() as s:
        r = dekking.meet(s, "IT")
        assert r.methode == "register"
        assert r.bron == "Normattiva Open Data (dati.normattiva.it): geldende leggi, decreti legislativi en de Codici"
        assert (r.totaal, r.aanwezig) == (3, 1)
        assert json.loads(r.ontbrekend) == [
            "urn:nir:stato:decreto.legislativo:2005-09-06;206",
            "urn:nir:stato:legge:1970-05-20;300",
        ]
        s.rollback()
