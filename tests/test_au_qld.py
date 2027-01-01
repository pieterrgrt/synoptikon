"""AU-QLD: Queensland Legislation, fixture en inventaris van NSW, VIC, SG, KR en IN (#186, #201)."""
from pathlib import Path

import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, legislation_qld, register, store
from synoptikon.models import Wettekst
from synoptikon.services import gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


def _fix():
    return legislation_qld.parse((FIX / "au_qld_sale_of_goods_kort.html").read_bytes(), "act-1896-006")


def test_qld_secties_koppen_en_pad():
    g = _fix()
    assert (g.wet_id, g.ruw_extensie, g.titel) == ("act-1896-006", "html", "Sale of Goods Act 1896")
    assert g.bron_url == "https://www.legislation.qld.gov.au/view/whole/html/inforce/current/act-1896-006"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "4", "5", "6", "Sch 1 s 1"]  # een section uit de schedule (#513)
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Short title" and per["1"].pad == "Part 1 Preliminary"
    assert per["1"].tekst == "This Act may be cited as the Sale of Goods Act 1896."
    assert per["3"].tekst.startswith("(1) In this Act—\naction includes counterclaim and set-off.")
    assert per["4"].pad == "Part 2 Formation of the contract › Division 1 Contract of sale"
    assert per["6"].pad == "Part 2 Formation of the contract › Division 2 Formalities of the contract"
    assert not any("2007 No." in a.tekst for a in g.artikelen)  # wijzigingsgeschiedenis (`s 3 amd 2007 No. 36`) valt weg


def test_qld_id_wordt_gecontroleerd():
    assert legislation_qld._id("act-1974-075") == "act-1974-075"
    with pytest.raises(ValueError):
        legislation_qld._id("../x")
    with pytest.raises(RuntimeError):
        legislation_qld.parse(b"<html><body>niets</body></html>", "act-1896-006")


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "AU-QLD"))
        s.commit()
        w = store.sla_op(s, "AU-QLD", _fix(), wet="SGA")
        assert (w.stelsel_code, w.aantal) == ("AU-QLD", 7)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "AU-QLD"))
        s.commit()


def test_register_bronnen_en_inventaris():
    assert {w.wet for w in register.WETTEN if w.stelsel == "AU-QLD"} == {"CQ", "LAA", "SGA", "FTA", "PA", "CPA"}
    b = gegevensbronnen.van("https://www.legislation.qld.gov.au/view/whole/html/inforce/current/act-1896-006")
    assert b.stelsel == "AU-QLD" and gegevensbronnen.mag_importeren(_fix().bron_url)
    per = bronnen_wereld.per_code()
    assert bronnen_wereld.status(per["AU-QLD"]) == "importer"
    for code in ("AU-NSW", "AU-VIC", "SG", "KR"):
        assert per[code].status == "geen_bron" and per[code].reden and per[code].bron
    assert per["IN"].status == "importer" and per["IN"].reden
