"""CA-NL: Statutes of Newfoundland and Labrador, fixture en inventaris van de Canadese provincies (#235)."""
from pathlib import Path

import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import assembly_nl, bronnen_wereld, register, store
from synoptikon.models import Wettekst
from synoptikon.services import gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


def _fix():
    return assembly_nl.parse((FIX / "ca_nl_sale_of_goods_kort.html").read_bytes(), "s06")


def test_nl_secties_koppen_en_delen():
    g = _fix()
    assert (g.wet_id, g.ruw_extensie, g.titel) == ("s06", "html", "SALE OF GOODS ACT")
    assert g.bron_url == "https://www.assembly.nl.ca/legislation/sr/statutes/s06.htm"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "4"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Short title" and per["1"].pad is None
    assert per["1"].tekst.startswith("This Act may be cited as the")
    assert "RSN1970" not in per["1"].tekst  # de bronvermelding valt weg
    assert per["2"].tekst.startswith("(1) In this Act") and '(a) "action" includes' in per["2"].tekst
    assert per["3"].pad == "PART I FORMATION OF THE CONTRACT"


def test_nl_id_wordt_gecontroleerd():
    assert assembly_nl._id("l16-1") == "l16-1"
    with pytest.raises(ValueError):
        assembly_nl._id("../x")
    with pytest.raises(RuntimeError):
        assembly_nl.parse(b"<html><body>niets</body></html>", "s06")


def test_lokale_import_van_fixture():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "CA-NL"))
        s.commit()
        w = store.sla_op(s, "CA-NL", _fix(), wet="SGA")
        assert (w.stelsel_code, w.aantal) == ("CA-NL", 4)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "CA-NL"))
        s.commit()


def test_register_bronnen_en_inventaris():
    assert {w.wet for w in register.WETTEN if w.stelsel == "CA-NL"} == {"LA", "SGA", "CPBPA", "CA"}
    assert gegevensbronnen.van("https://www.assembly.nl.ca/legislation/sr/statutes/s06.htm").stelsel == "CA-NL"
    per = bronnen_wereld.per_code()
    assert bronnen_wereld.status(per["CA-NL"]) == "importer"
    for code in ("CA-NB", "CA-NS", "CA-PE", "CA-SK", "CA-NU", "CA-YT"):
        assert per[code].status == "geen_bron" and per[code].reden and per[code].bron
    for code in ("CA-AB", "CA-MB", "CA-NT"):
        assert per[code].status == "onbekend" and per[code].reden
