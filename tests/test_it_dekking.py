"""IT: dekkingsmeting tegen de geldende leggi, decreti legislativi en Codici uit Normattiva Open Data."""
import json
from collections import Counter
from datetime import date
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import normattiva_register
from synoptikon.importers.afbakening import Selectie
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


def test_afgebakend_filtert_op_titel_maar_houdt_codici():
    def haal(den, pagina):
        if den != "LEGGE":
            return {"listaAtti": [], "numeroAttiTrovati": 0}
        rij = {"denominazioneAtto": "LEGGE", "giornoProvvedimento": "1", "meseProvvedimento": "2", "annoProvvedimento": "1990"}
        return {"numeroAttiTrovati": 2, "listaAtti": [
            {**rij, "numeroProvvedimento": "1", "titoloAtto": "[Modifica alla legge 2.  (090U0001)  ]"},
            {**rij, "numeroProvvedimento": "2", "titoloAtto": "[Disciplina del contratto.  (090U0002)  ]"},
        ]}

    sel = normattiva_register.afgebakend(haal, (FIX / "normattiva_codici.zip").read_bytes())
    assert "urn:nir:stato:legge:1990-02-01;2" in sel.binnen
    assert "urn:nir:stato:legge:1990-02-01;1" not in sel.binnen
    assert "urn:nir:stato:regio.decreto:1942-03-16;262" in sel.binnen
    assert sel.redenen == {"wijzigingswet": 1}


def test_dekking_it_tegen_register(monkeypatch):
    monkeypatch.setattr(normattiva_register, "afgebakend", lambda: Selectie({
        "urn:nir:stato:legge:1970-05-20;300",
        "urn:nir:stato:decreto.legislativo:2005-09-06;206",
        "urn:nir:stato:regio.decreto:1942-03-16;262",
    }, Counter({"wijzigingswet": 1234})))
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"urn:nir:stato:regio.decreto:1942-03-16;262"})
    with session() as s:
        r = dekking.meet(s, "IT")
        assert r.methode == "register"
        assert r.bron.startswith("Normattiva Open Data") and r.bron.endswith("(1.234 buiten de telling)")
        assert (r.totaal, r.aanwezig) == (3, 1)
        assert json.loads(r.ontbrekend) == [
            "urn:nir:stato:decreto.legislativo:2005-09-06;206",
            "urn:nir:stato:legge:1970-05-20;300",
        ]
        s.rollback()


def test_articolo_unico_is_artikel_1():
    from synoptikon.importers import normattiva

    xml = """<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"><act>
<preface><p><docType>LEGGE</docType> <docDate date="1959-07-19">19 luglio 1959</docDate> <docNumber>606</docNumber>
<docTitle>Scambi di energia elettrica.</docTitle></p></preface>
<body><article><num>Articolo unico.</num><heading/><paragraph><content><p>De tekst.</p></content></paragraph></article></body>
</act></akomaNtoso>"""
    g = normattiva.parse(xml.encode(), "urn:nir:stato:legge:1959-07-30;606", deel=None)
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("1", "De tekst.")]
    assert g.titel == "Legge 19 luglio 1959, n. 606. Scambi di energia elettrica"
