"""CZ: e-Sbírka-versies en fragmenttekst, zonder netwerk in de tests."""
import json
from datetime import date
from pathlib import Path

from synoptikon.importers import bronnen_wereld, esbirka, register
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.services import gegevensbronnen

FIX = Path(__file__).parent / "fixtures"
IRI = "https://opendata.eselpoint.gov.cz/esel-esb/eli/cz/sb/2012/89/2026-01-01"


def test_kies_nieuwste_geldende_versie_niet_toekomstige():
    data = (FIX / "esbirka_oz_002.json").read_bytes()
    assert esbirka.kies_versie(data, "sb/2012/89", date(2026, 12, 21)) == IRI
    assert esbirka.kies_versie(data, "sb/2012/89", date(2026, 1, 1)) == IRI
    assert esbirka.kies_versie(data, "sb/2012/89", date(2025, 12, 31)).endswith("/2025-07-01")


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
    assert gezien == [esbirka.ACT]
    assert g.versie == "2026-01-01" and len(g.artikelen) == 3


def test_register_en_bron_sluiten_op_dekkingsids_aan():
    wetten = [w for w in register.WETTEN if w.stelsel == "CZ"]
    assert len(wetten) == 6 and all(w.importer == "esbirka" for w in wetten)
    assert {_wet_id(w) for w in wetten} == {
        "sb/2012/89", "sb/1993/1", "sb/2012/90", "sb/1963/99", "sb/2012/91", "sb/1992/634",
    }
    assert bronnen_wereld.status(bronnen_wereld.per_code()["CZ"]) == "importer"
    bron = gegevensbronnen.van("https://opendata.eselpoint.gov.cz/sparql")
    assert bron.stelsel == "CZ" and bron.hergebruik == "open"
