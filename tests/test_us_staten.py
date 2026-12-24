"""US-DE en US-FL: Delaware Code en Florida Statutes, fixtures en inventaris (#214)."""
from pathlib import Path

import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, delcode, flsenate, register, store
from synoptikon.models import Wettekst
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_delaware_secties_koppen_en_alinea_s():
    g = delcode.parse((FIX / "us_de_dgcl_kort.html").read_bytes(), "8/1")
    assert (g.wet_id, g.ruw_extensie) == ("8/1", "html")
    assert g.bron_url == "https://delcode.delaware.gov/title8/c001/index.html"
    assert [a.nummer for a in g.artikelen] == ["101", "106", "107"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["101"].opschrift == "Incorporators; how corporation formed; purposes"
    assert per["101"].pad == "CHAPTER 1. General Corporation Law › Subchapter I. Formation"
    assert per["101"].tekst.startswith("(a) Any person") and "\n\n(b) A corporation" in per["101"].tekst
    assert "Del. Laws" not in per["101"].tekst  # de bronvermelding na de laatste alinea valt weg


def test_delaware_id_naar_pad():
    assert delcode._hoofdstukpad("8/1") == "title8/c001"
    assert delcode._hoofdstukpad("6/2A") == "title6/c002A"
    with pytest.raises(ValueError):
        delcode._hoofdstukpad("8")


def test_florida_secties_catchline_en_leden():
    g = flsenate.parse((FIX / "us_fl_605_kort.html").read_bytes(), "605", jaar=2025)
    assert g.titel == "Florida Statutes Chapter 605 · Florida Revised Limited Liability Company Act"
    assert g.versie == "2025" and g.bron_url.endswith("/Laws/Statutes/2025/Chapter605/All")
    assert [a.nummer for a in g.artikelen] == ["605.0101", "605.0104"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["605.0101"].opschrift == "Short title"
    assert per["605.0101"].tekst.startswith("Sections 605.0101-605.1108 may be cited")
    assert "s. 2, ch. 2013-180" not in per["605.0101"].tekst  # History valt weg
    assert "\n\n(1) The internal affairs" in per["605.0104"].tekst
    assert per["605.0104"].pad.endswith("Chapter 605 Florida Revised Limited Liability Company Act")


def test_lokale_import_van_fixtures():
    for stelsel in ("US-DE", "US-FL"):
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == stelsel))
            s.commit()
    de = delcode.parse((FIX / "us_de_dgcl_kort.html").read_bytes(), "8/1")
    fl = flsenate.parse((FIX / "us_fl_605_kort.html").read_bytes(), "605", jaar=2025)
    with database.session() as s:
        w = store.sla_op(s, "US-DE", de, wet="DGCL")
        assert (w.stelsel_code, w.aantal) == ("US-DE", 3)
        w = store.sla_op(s, "US-FL", fl, wet="FRLLCA")
        assert (w.stelsel_code, w.aantal) == ("US-FL", 2)
        for stelsel in ("US-DE", "US-FL"):
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == stelsel))
        s.commit()


def test_register_bronnen_en_inventaris():
    assert {w.stelsel for w in register.WETTEN if w.importer in ("delcode", "flsenate")} == {"US-DE", "US-FL"}
    assert len({(w.stelsel, w.wet) for w in register.WETTEN if w.stelsel in ("US-DE", "US-FL")}) == 16
    assert gegevensbronnen.van("https://delcode.delaware.gov/title8/c001/index.html").stelsel == "US-DE"
    assert gegevensbronnen.van("https://www.flsenate.gov/Laws/Statutes/2025/Chapter605/All").stelsel == "US-FL"
    per = bronnen_wereld.per_code()
    assert bronnen_wereld.status(per["US-DE"]) == bronnen_wereld.status(per["US-FL"]) == "importer"
    assert per["US-AZ"].status == "gepland"
    for code in ("US-NY", "CA-BC"):
        assert per[code].status == "geen_bron" and per[code].reden
    assert bronnen_wereld.status(per["CA-ON"]) == "importer"  # sinds #251


def test_verwijzingen_naar_staatswetten():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("§ 102 DGCL")] == [("US-DE", "102", "DGCL")]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("§ 2A-103 DE UCC 2A")] == [("US-DE", "2A-103", "DE UCC 2A")]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("§ 605.0102 FRLLCA")] == [("US-FL", "605.0102", "FRLLCA")]
