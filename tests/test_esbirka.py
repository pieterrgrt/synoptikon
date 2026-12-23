"""CZ: e-Sbírka-versies en fragmenttekst, zonder netwerk in de tests."""
import json
import re
from datetime import date
from pathlib import Path

import httpx
import pytest

from synoptikon.importers import bronnen_wereld, esbirka, register
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.models import Wettekst
from synoptikon.services import gegevensbronnen, wetboek
from synoptikon.services.artikelen import citeer, formatteer_bereik, parse_bereik

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def lege_versielijst():
    esbirka.versie_bestand().unlink(missing_ok=True)
    yield
    esbirka.versie_bestand().unlink(missing_ok=True)


def test_kies_nieuwste_geldende_versie_niet_toekomstige():
    datums = esbirka._index((FIX / "esbirka_oz_002.json").read_bytes())["sb/2012/89"]
    assert esbirka.kies_datum(datums, date(2026, 12, 21)) == "2026-01-01"
    assert esbirka.kies_datum(datums, date(2026, 1, 1)) == "2026-01-01"
    assert esbirka.kies_datum(datums, date(2025, 12, 31)) == "2025-07-01"


def test_parse_fragmenten_koppen_alineas_en_verwijzingen():
    g = esbirka.parse((FIX / "esbirka_oz_sparql.json").read_bytes(), "sb/2012/89",
                      titel="Občanský zákoník", versie="2026-01-01")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    assert g.versie == "2026-01-01" and g.ruw_extensie == "json" and g.stijl == "§"
    a1, a2, a3 = g.artikelen
    assert a1.pad == "ČÁST PRVNÍ › HLAVA I › Díl 1"
    assert a1.tekst.startswith("(1) Ustanovení právního řádu")
    assert "\n\n(2) Nezakazuje-li to zákon" in a1.tekst
    assert "Listinou základních práv a svobod" in a2.tekst
    assert "<a " not in a2.tekst and "data-odkaz-id" not in a2.tekst
    assert "\n\na) každý má právo" in a3.tekst
    assert "§ 1" not in a1.tekst


def test_haal_op_koppelt_versie_en_fragmenten(monkeypatch):
    gezien = []
    monkeypatch.setattr(esbirka, "_haal", lambda url: gezien.append(url) or (FIX / "esbirka_oz_002.json").read_bytes())
    bindings = json.loads((FIX / "esbirka_oz_sparql.json").read_text())["results"]["bindings"]
    monkeypatch.setattr(esbirka, "_haal_fragmenten", lambda iri: bindings)
    g = esbirka.haal_op("sb/2012/89", titel="Občanský zákoník", peildatum=date(2026, 12, 21))
    assert g.versie == "2026-01-01" and len(g.artikelen) == 3
    assert g.bron_url == "https://e-sbirka.gov.cz/sb/2012/89/2026-01-01"
    assert gegevensbronnen.van(g.bron_url).stelsel == "CZ"
    esbirka.haal_op("sb/2012/89", peildatum=date(2026, 12, 21))
    assert gezien == [esbirka.ACT]  # één keer per ronde, ook voor de tweede wet
    assert json.loads(esbirka.versie_bestand().read_text())["sb/2012/89"][:1] == ["0000-00-00"]


def test_alleen_de_afgekondigde_tekst_telt_als_de_wet_al_geldt():
    assert esbirka.kies_datum(["0000-00-00"], date(2026, 12, 23), ingegaan=True) == "0000-00-00"
    assert esbirka.kies_datum(["0000-00-00"], date(2026, 12, 23)) is None
    assert esbirka.kies_datum(["0000-00-00", "2027-01-01"], date(2026, 12, 23), ingegaan=True) is None
    assert esbirka.versienaam("0000-00-00") == "vyhlášené znění"
    assert esbirka.bron_url("sb/1933/243", "0000-00-00") == "https://e-sbirka.gov.cz/sb/1933/243"


def test_register_en_bron_sluiten_op_dekkingsids_aan():
    wetten = [w for w in register.WETTEN if w.stelsel == "CZ"]
    assert len(wetten) == 6 and all(w.importer == "esbirka" for w in wetten)
    assert {_wet_id(w) for w in wetten} == {
        "sb/2012/89", "sb/1993/1", "sb/2012/90", "sb/1963/99", "sb/2012/91", "sb/1992/634",
    }
    assert bronnen_wereld.status(bronnen_wereld.per_code()["CZ"]) == "importer"
    bron = gegevensbronnen.van("https://opendata.eselpoint.gov.cz/sparql")
    assert bron.stelsel == "CZ" and bron.hergebruik == "open"


def _herstel(wet_id):
    return esbirka.parse(json.loads((FIX / "esbirka_herstel.json").read_text())[wet_id], wet_id)


def test_ongenummerde_leden_opschrift_en_nadpis_nad():
    a, b = _herstel("sb/2012/89").artikelen
    assert (a.nummer, a.opschrift) == ("2910", "Porušení zákona")
    assert a.tekst.startswith("Škůdce, který vlastním zaviněním poruší povinnost stanovenou zákonem")
    assert "Porušení zákona" not in a.tekst
    assert (b.nummer, b.opschrift) == ("2911", "Domněnka nedbalosti")
    assert b.tekst.startswith("Způsobí-li škůdce") and "Domněnka" not in b.tekst and "Domněnka" not in a.tekst


def test_clanek_is_een_artikel():
    g = _herstel("sb/1993/1")
    assert g.stijl == "Art"
    [a] = g.artikelen
    assert a.nummer == "3" and a.tekst.startswith("Součástí ústavního pořádku") and a.pad == "HLAVA PRVNÍ"


def test_zmps_paragraaf_2_heeft_tekst():
    [a] = _herstel("sb/2012/91").artikelen
    assert a.nummer == "2" and a.tekst.startswith("Zákon se použije v mezích")
    assert a.opschrift == "Mezinárodní smlouvy a předpisy Evropské unie"


def _frag(nr, typ, citatie="", tekst="", ouder=None):
    uit = {"oznaceni": {"value": nr}, "poradi": {"value": nr}, "typ": {"value": esbirka.POJEM + typ},
           "citace": {"value": citatie}, "tekst": {"value": tekst}}
    return uit | ({"predka": {"value": ouder}} if ouder else {})


def test_paragraaf_onder_clanek_nadpis_nad_voor_een_kop_en_lege_artikelen(caplog):
    g = esbirka.parse([
        _frag("01", "Nadpis_nad", tekst="Úvod"), _frag("02", "Hlava", "Hlava I", "HLAVA I"),
        _frag("03", "Clanek", "Čl. I", ouder="02"), _frag("04", "Paragraf", "§ 1", "§ 1", "03"),
        _frag("05", "Odrazka_Rb", tekst="Text.", ouder="04"),
        _frag("06", "Clanek", "Čl. II", ouder="02"), _frag("07", "Paragraf", "§ 1", "§ 1", "06"),
    ], "sb/1900/1")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("I:1", "Text."), ("II:1", "—")]
    assert g.artikelen[0].pad == "Úvod › HLAVA I" and g.stijl == "§"
    assert "1 van 2 artikelen zonder tekst" in caplog.text


def test_bladeren_op_volgordesleutel_over_drie_paginas(monkeypatch):
    rijen = [_frag(f"{i:02}", "Paragraf", f"§ {i}") for i in range(1, 6)]
    vragen = []

    def antwoord(verzoek):
        vraag = verzoek.url.params["query"]
        vragen.append(vraag)
        na = re.search(r'STR\(\?poradi\) > "([^"]*)"', vraag).group(1)
        return httpx.Response(200, json={"results": {"bindings": [r for r in rijen if r["poradi"]["value"] > na][:2]}})

    monkeypatch.setattr(esbirka, "PAGINA", 2)
    monkeypatch.setattr(esbirka, "client", lambda **k: httpx.Client(transport=httpx.MockTransport(antwoord)))
    assert esbirka._haal_fragmenten("x") == rijen
    assert len(vragen) == 3 and not any("OFFSET" in v for v in vragen)


def test_grondwet_bereik_in_clanky_en_afgekondigde_tekst_zonder_datum():
    assert formatteer_bereik("CZ", ["5", "1"], "Ústava") == "čl. 1–5"
    assert parse_bereik("CZ", "čl. 1–5") == parse_bereik("CZ", "§§ 1–5")
    assert formatteer_bereik("CZ", ["1", "5"]).startswith("§§ ")
    regel = wetboek.peil(Wettekst(stelsel_code="CZ", versie="vyhlášené znění", bron_url="https://e-sbirka.gov.cz/sb/1933/243"))
    assert regel.startswith("vyhlášené znění · ") and "sinds" not in regel


def test_grondwet_citeert_in_clanky():
    assert citeer("CZ", "3", "Ústava") == "čl. 3 Ústava"
    assert citeer("CZ", "2910", None).startswith("§ 2910")
