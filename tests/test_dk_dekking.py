"""DK: dekkingsmeting tegen de geldende love en lovbekendtgørelser (zoekservice van Retsinformation)."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import retsinformation_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_love_pagineert_en_filtert():
    pagina_s = {
        0: json.loads((FIX / "retsinformation_zoek_p1.json").read_text()),
        1: json.loads((FIX / "retsinformation_zoek_p2.json").read_text()),
    }
    gezien = []

    def haal(page):
        gezien.append(page)
        return pagina_s[page]

    assert retsinformation_register.geldende_love(haal) == {
        "lta/2026/1330", "lta/2026/1276", "lta/2021/1853", "retsinfo/1683/11000", "lta/1953/169",
    }
    assert gezien == [0, 1]


def test_dekking_dk_tegen_register(monkeypatch):
    monkeypatch.setattr(retsinformation_register, "geldende_love",
                        lambda: {"lta/2021/1853", "lta/2026/1330"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"lta/2021/1853"})
    with session() as s:
        r = dekking.meet(s, "DK")
        assert r.methode == "register"
        assert r.bron == ("Retsinformation: geldende love (LOV) en lovbekendtgørelser (LBK), "
                          "zonder historische LBK's en wijzigingswetten")
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["lta/2026/1330"]
        s.rollback()


def test_bulk_denemarken_met_limiet_en_herstart(monkeypatch):
    from sqlalchemy import delete

    from synoptikon import db as database
    from synoptikon.importers import bulk, retsinformation
    from synoptikon.models import Wettekst

    xml = (FIX / "retsinformation_aftl.xml").read_bytes()
    monkeypatch.setattr(retsinformation_register, "geldende_love", lambda: {"lta/2099/2", "lta/2099/1"})
    gezien = []

    def haal_op(eli, titel=None):
        gezien.append(eli)
        return retsinformation.parse(xml, eli)

    monkeypatch.setattr(retsinformation, "haal_op", haal_op)
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "DK", Wettekst.wet_id.like("lta/2099/%")))
        s.commit()
    fabriek = database.session_factory()
    try:
        tel = bulk.denemarken(fabriek, parallel=1, limiet=1, melder=lambda _: None)
        assert tel == {"nieuw": 1, "overgeslagen": 0, "fout": 0}
        assert gezien == ["lta/2099/1"]
        tel = bulk.denemarken(fabriek, parallel=1, melder=lambda _: None)
        assert tel == {"nieuw": 1, "overgeslagen": 0, "fout": 0}
        assert gezien == ["lta/2099/1", "lta/2099/2"]
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "DK", Wettekst.wet_id.like("lta/2099/%")))
            s.commit()
