"""CH: Fedlex en de dekkingsmeting tegen de geldende Bundesgesetze."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx
import pytest

from synoptikon.db import session
from synoptikon.importers import fedlex
from synoptikon.models import Wettekst
from synoptikon.services import dekking
from synoptikon.services.wetboek import FEDLEX_VOORBEHOUD, peil

FIX = Path(__file__).parent / "fixtures"


def test_geldende_bundesgesetze_uit_sparql_json():
    antwoord = json.loads((FIX / "fedlex_bundesgesetze.json").read_text())
    assert fedlex.geldende_bundesgesetze(lambda: antwoord) == {
        "eli/cc/24/233_245_233",
        "eli/cc/27/317_321_377",
        "eli/cc/1988/1776_1776_1776",
        "eli/cc/1999/404",
    }


def test_dekking_ch_tegen_register(monkeypatch):
    monkeypatch.setattr(fedlex, "geldende_bundesgesetze", lambda: {"eli/cc/24/233_245_233", "eli/cc/1999/404"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"eli/cc/24/233_245_233"})
    with session() as s:
        r = dekking.meet(s, "CH")
        assert r.methode == "register"
        assert r.bron == "Fedlex SR: geldende Bundesgesetze en de Bundesverfassung"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["eli/cc/1999/404"]
        s.rollback()


def test_zgb_telt_als_aanwezig_bij_wettekst(monkeypatch):
    monkeypatch.setattr(fedlex, "geldende_bundesgesetze", lambda: {"eli/cc/24/233_245_233"})
    with session() as s:
        s.add(Wettekst(wet_id="eli/cc/24/233_245_233", stelsel_code="CH", titel="ZGB", versie="2026-07-01",
                       grootte=6, bron_url="https://www.fedlex.admin.ch/eli/cc/24/233_245_233/de"))
        s.flush()
        r = dekking.meet(s, "CH")
        assert (r.totaal, r.aanwezig) == (1, 1)
        s.rollback()


def test_haal_op_nooit_uit_filestore_van_data_admin(monkeypatch):
    """robots.txt van fedlex.data.admin.ch sluit /filestore/* uit (#305): het bestand komt van www.fedlex.admin.ch."""
    gezien = []
    pad = "/filestore/fedlex.data.admin.ch/eli/cc/24/233_245_233/20260101/de/xml/x.xml"

    def antwoord(verzoek):
        gezien.append(str(verzoek.url))
        if verzoek.method == "POST":
            return httpx.Response(200, json={"results": {"bindings": [
                {"d": {"value": "2026-01-01"}, "f": {"value": "https://fedlex.data.admin.ch" + pad}}]}})
        return httpx.Response(200, content=(FIX / "fedlex_zgb.xml").read_bytes())

    monkeypatch.setattr(fedlex, "client", lambda **k: httpx.Client(transport=httpx.MockTransport(antwoord)))
    g = fedlex.haal_op("cc/24/233_245_233")
    assert g.artikelen and g.versie == "2026-01-01"
    assert gezien == [fedlex.SPARQL, "https://www.fedlex.admin.ch" + pad]


def test_haal_op_weigert_onbekend_adres():
    with pytest.raises(ValueError):
        fedlex._via_web("https://elders.example/filestore/x.xml")


def test_fedlex_voorbehoud_bij_de_wettekst():
    w = Wettekst(stelsel_code="CH", versie="2026-07-01", bron_url="https://www.fedlex.admin.ch/eli/cc/24/233_245_233/de")
    assert FEDLEX_VOORBEHOUD in peil(w)
    w.bron_url = "https://www.gesetze-im-internet.de/bgb/"
    assert FEDLEX_VOORBEHOUD not in peil(w)
    assert FEDLEX_VOORBEHOUD in peil(Wettekst(stelsel_code="CH", versie="2026-07-01")), "ingelezen uit een lokaal bestand"
    assert FEDLEX_VOORBEHOUD not in peil(Wettekst(stelsel_code="DE", versie="2026-07-01"))


def test_fedlex_voorbehoud_op_elke_pagina(client):
    """In de voettekst van base.html, zodat ook zoekfragmenten, thema's en vergelijkingskolommen eronder vallen."""
    for pad in ("/", "/opzoeken?q=ZGB", "/vragen/eigendomsoverdracht-roerende-zaken", "/artikelen", "/bronnen"):
        assert FEDLEX_VOORBEHOUD in client.get(pad).text, pad


def test_regeleinde_in_de_titel_wordt_een_spatie():
    el = ET.fromstring(f'<docTitle xmlns="{fedlex.A[1:-1]}">Bundesgesetz<br/>betreffend <br/>den Kauf</docTitle>')
    assert fedlex._tekst(el) == "Bundesgesetz betreffend den Kauf"
