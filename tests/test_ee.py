"""EE: Riigi Teataja (parsertest met fixture, register, dekking en verwijzingen)."""
from pathlib import Path

import httpx
import pytest

from synoptikon.importers import bronnen_wereld, register, riigiteataja, riigiteataja_register
from synoptikon.services import dekking, gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


def _herken(t: str) -> list[tuple]:
    from synoptikon.services.artikelen import herken

    return [(r.stelsel, r.nummer, r.wet) for r in herken(t)]


@pytest.fixture(scope="module")
def ps():
    return riigiteataja.parse(
        (FIX / "ee_ps_kort.xml").read_bytes(),
        "111042025003",
        titel=None,
    )


def test_parse_artikelen_koppen_en_metadata(ps):
    assert ps.wet_id == "111042025003"
    assert ps.titel == "Eesti Vabariigi põhiseadus"
    assert ps.versie == "2025-04-11"
    assert ps.bron_url == "https://www.riigiteataja.ee/akt/111042025003"
    assert ps.ruw_extensie == "xml" and ps.ruw.startswith(b"<?xml")
    assert [a.nummer for a in ps.artikelen] == ["1", "2", "3"]
    per = {a.nummer: a for a in ps.artikelen}
    a1 = per["1"]
    assert a1.opschrift == "Eesti riiklik korraldus"
    assert a1.pad == "1. peatükk · ÜLDISED SÄTTED"
    assert a1.tekst.startswith("(1) Eesti on iseseisev")
    assert "\n\n(2) Eesti riigivõimu teostab rahvas" in a1.tekst
    assert "muutmismarge" not in a1.tekst.lower()
    assert per["2"].pad == "1. peatükk · ÜLDISED SÄTTED"
    assert "\n1) seadusandlik võim kuulub rahvale;\n2) täidesaatev võim kuulub Vabariigi Valitsusele." in per["2"].tekst
    assert "valdkonna eest vastutav minister määrusega." in per["2"].tekst
    assert "./dyn=" not in per["2"].tekst
    assert per["3"].pad == "2. peatükk · RIIK JA KODANIKE ÕIGUSED"
    assert per["3"].tekst == "Ühtegi isikut ei või süüdistada teos, mida ta ei ole toime pannud."


def test_haal_op_gebruikt_xml_api(monkeypatch, ps):
    gezien = []

    def dienst(verzoek):
        gezien.append(str(verzoek.url))
        return httpx.Response(200, content=(FIX / "ee_ps_kort.xml").read_bytes())

    monkeypatch.setattr(riigiteataja, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(dienst)))
    g = riigiteataja.haal_op("111042025003")
    assert gezien == ["https://www.riigiteataja.ee/public-api/api/v1/akt/111042025003/xml"]
    assert g.titel == "Eesti Vabariigi põhiseadus" and [a.nummer for a in g.artikelen] == ["1", "2", "3"]


def test_register_ee_heeft_tien_kernwetten():
    ee = [w for w in register.WETTEN if w.stelsel == "EE"]
    assert len(ee) == 10
    assert all(w.importer == "riigiteataja" for w in ee)
    assert {w.wet for w in ee} == {None, "TsÜS", "AÕS", "VÕS", "PKS", "PärS", "ÄS", "TKS", "TsMS", "REÕS"}
    assert next(w for w in ee if w.wet is None).titel == "Eesti Vabariigi põhiseadus"
    assert next(w for w in ee if w.wet is None).id == "111042025003"


def test_geldende_seadused_pagineert_en_filtert():
    paginas = {
        0: {"results": [
            {"id": 111, "reportStatus": "KEHTIV", "title": "Esimene"},
            {"id": 222, "reportStatus": "KEHTETU", "title": "Ingetrokken"},
        ]},
        2: {"results": [
            {"id": 333, "reportStatus": "KEHTIV", "title": "Derde"},
        ]},
    }
    gezien = []

    def haal(offset):
        gezien.append(offset)
        return paginas[offset]

    assert riigiteataja_register.geldende_seadused(haal, per_pagina=2) == {"111", "333"}
    assert gezien == [0, 2]


def test_dekking_ee_tegen_register(monkeypatch):
    monkeypatch.setattr(riigiteataja_register, "geldende_seadused", lambda: {"111042025003", "131122024048"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"111042025003"})
    from synoptikon.db import session

    with session() as s:
        r = dekking.meet(s, "EE")
        assert r.methode == "register"
        assert r.bron == "Riigi Teataja: geldende seadused (categorie seadused), zonder kehtetud en tulevikud"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert '"131122024048"' in r.ontbrekend
        s.rollback()


def test_bron_en_inventaris_ee():
    bron = gegevensbronnen.van("https://www.riigiteataja.ee/akt/111042025003")
    assert bron is not None and bron.stelsel == "EE"
    inv = bronnen_wereld.per_code()["EE"]
    assert inv.bron == "Riigi Teataja (riigiteataja.ee, geconsolideerde XML)"
    assert bronnen_wereld.status(inv) == "importer"


def test_estse_verwijzingen():
    assert _herken("§ 36 VÕS") == [("EE", "36", "VÕS")]
    assert _herken("§ 1 PS") == [("EE", "1", "PS")]
    assert _herken("§ 1 TsÜS") == [("EE", "1", "TsÜS")]
