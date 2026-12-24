"""US-PA: Pennsylvania Consolidated Statutes (palegis.us) en de zes staten van #237, fixtures en inventaris."""
from pathlib import Path

import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, palegis, register, store
from synoptikon.models import Wettekst
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _fixture():
    return palegis.parse((FIX / "us_pa_13_kort.html").read_bytes(), "13")


def test_pennsylvania_secties_koppen_en_geschiedenis():
    g = _fixture()
    assert (g.wet_id, g.ruw_extensie) == ("13", "html")
    assert g.bron_url == "https://www.palegis.us/statutes/consolidated/view-statute?txtType=HTM&ttl=13"
    assert [a.nummer for a in g.artikelen] == ["1301", "1302"]  # § 9999 staat na de appendix en valt weg
    a = g.artikelen[0]
    assert a.opschrift == "Territorial applicability; parties' power to choose applicable law"
    assert a.pad == "CHAPTER 13 · TERRITORIAL APPLICABILITY AND GENERAL RULES"
    assert a.tekst.startswith("(a) Agreement; reasonable relation requirement.--Except as otherwise provided")
    assert "\n\n(c) Mandatory applicability of title.--" in a.tekst
    assert "P.L.450" not in a.tekst and "2024 Amendment" not in a.tekst  # wijzigingsgeschiedenis valt weg


def test_pennsylvania_id_wordt_gecontroleerd():
    with pytest.raises(ValueError):
        palegis.haal_op("13/1")


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "US-PA"))
        s.commit()
        w = store.sla_op(s, "US-PA", _fixture(), wet="PA UCC")
        assert (w.stelsel_code, w.aantal) == ("US-PA", 2)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "US-PA"))
        s.commit()


def test_register_bronnen_en_inventaris():
    assert {(w.wet, w.id) for w in register.WETTEN if w.stelsel == "US-PA"} == {("PA UCC", "13"), ("PA Corp.", "15"), ("PA Jud.", "42")}
    assert gegevensbronnen.van("https://www.palegis.us/statutes/consolidated/view-statute?txtType=HTM&ttl=13").stelsel == "US-PA"
    per = bronnen_wereld.per_code()
    assert bronnen_wereld.status(per["US-PA"]) == "importer"
    assert per["US-AZ"].status == "gepland"
    for code in ("US-OR", "US-IL", "US-OH", "US-MA"):
        assert per[code].status == "geen_bron" and per[code].reden


def test_verwijzingen_naar_pennsylvania():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("§ 2A103 PA UCC")] == [("US-PA", "2A103", "PA UCC")]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("§ 5524 PA Jud.")] == [("US-PA", "5524", "PA Jud.")]
