"""CA-ON: Ontario e-Laws, fixture en register (#251)."""
import json
from pathlib import Path

import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, ontario, register, store
from synoptikon.models import Wettekst
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _fix():
    return ontario.parse((FIX / "ca_on_sale_of_goods_kort.json").read_bytes(), "90s01")


def test_on_secties_koppen_en_delen():
    g = _fix()
    assert (g.wet_id, g.ruw_extensie, g.versie) == ("90s01", "json", "1994-12-09")
    assert g.titel == "Sale of Goods Act, R.S.O. 1990, c. S.1"
    assert g.bron_url == "https://www.ontario.ca/laws/statute/90s01"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "4", "5"]  # §99 staat na SCHEDULE en valt weg
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Definitions and interpretation" and per["1"].pad is None
    assert per["1"].tekst.startswith("(1) In this Act,") and "“buyer” means the person who buys" in per["1"].tekst
    assert "R.S.O." not in per["4"].tekst and "1990, c. S.1, s. 4" not in per["4"].tekst  # de bronvermelding valt weg
    assert per["2"].pad == "PART I FORMATION OF THE CONTRACT"
    assert per["5"].tekst == "(repealed)"


def test_on_toekomstige_tekst_en_fouten():
    html = ('<p class="section"><a name="BK1"></a><b>1 </b>(1) Nu geldend. <span class="citation">2020, c. 1.</span></p>'
            '<p class="Pnote"><span>Note: On a day to be named, ...</span></p>'
            '<p class="Ysubsection"><span>(2) Nog niet van kracht.</span></p>'
            '<p class="subsection">(3) Wel van kracht.</p>')
    g = ontario.parse(json.dumps({"content": html, "title": "Test"}), "90x01")
    assert g.artikelen[0].tekst == "(1) Nu geldend.\n\n(3) Wel van kracht."
    with pytest.raises(RuntimeError):
        ontario.parse(json.dumps({"message": "Legal act document statute/x not found"}), "90x01")
    with pytest.raises(RuntimeError):
        ontario.parse(json.dumps({"content": "<p class=\"MsoNormal\">niets</p>"}), "90x01")


def test_on_id_wordt_gecontroleerd():
    assert ontario._id("90b16") == "90b16"
    for fout in ("../x", "90b16/x", "9"):
        with pytest.raises(ValueError):
            ontario._id(fout)


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "CA-ON"))
        s.commit()
        w = store.sla_op(s, "CA-ON", _fix(), wet="SGA")
        assert (w.stelsel_code, w.aantal) == ("CA-ON", 5)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "CA-ON"))
        s.commit()


def test_register_bronnen_en_inventaris():
    assert {w.wet for w in register.WETTEN if w.stelsel == "CA-ON"} == {"OBCA", "SGA", "CPA", "LA", "CJA"}
    assert gegevensbronnen.van("https://www.ontario.ca/laws/statute/90b16").stelsel == "CA-ON"
    per = bronnen_wereld.per_code()
    assert bronnen_wereld.status(per["CA-ON"]) == "importer"


def test_verwijzingen_naar_ontario():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("s 5 OBCA")] == [("CA-ON", "5", "OBCA")]
