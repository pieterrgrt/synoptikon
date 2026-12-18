"""SI: PISRS-teksten parsen (fixture, geen netwerk), register, inventaris en dekking."""
import json
from pathlib import Path

import pytest

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, pisrs, pisrs_register, register
from synoptikon.importers.http import Ongewijzigd
from synoptikon.services import artikelen, dekking, gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def oz():
    return pisrs.parse((FIX / "si_oz.json").read_bytes(), "ZAKO1263",
                       titel="Obligacijski zakonik (OZ)", versie="NPB 4")


def test_parse_artikelen_koppen_en_opschriften(oz):
    assert oz.titel == "Obligacijski zakonik (OZ)" and oz.versie == "NPB 4"
    assert [a.nummer for a in oz.artikelen] == ["1", "2"]
    a1, a2 = oz.artikelen
    assert a1.opschrift == "Uporaba tega zakonika"
    assert a1.pad == "PRVA KNJIGA: SPLOŠNI DEL › I. poglavje: TEMELJNA NAČELA"
    assert a1.tekst.startswith("(1) Ta zakonik vsebuje temeljna načela")
    assert "\n\n(2) Za obligacijska razmerja" in a1.tekst
    assert a2.opschrift == "Dispozitivna narava zakonskih določb"
    assert a2.tekst.startswith("Udeleženci oziroma udeleženke")


def test_parse_opschrift_na_nummer_en_html():
    payload = {
        "data": {"besedilo": [
            {"struktura": "del", "vsebina": "I. DEL<br /> SKUPNE DOLOČBE"},
            {"struktura": "oddelek", "vsebina": "1. oddelek: SPLOŠNO"},
            {"struktura": "clen", "vsebina": "1. člen"},
            {"struktura": "clen", "vsebina": "Vsebina zakona"},
            {"struktura": "odstavek", "vsebina": "Ta <b>zakon</b> določa <i>pravila</i>."},
            {"struktura": "napaka", "vsebina": "<hr />"},
            {"struktura": "clen", "vsebina": "2. člen"},
            {"struktura": "odstavek", "vsebina": "Drugi člen."},
        ]}
    }
    g = pisrs.parse(json.dumps(payload), "ZAKO4291", titel="t", versie="NPB 24")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("1", "Vsebina zakona"), ("2", None)]
    assert g.artikelen[0].pad == "I. DEL · SKUPNE DOLOČBE › 1. oddelek: SPLOŠNO"
    assert g.artikelen[0].tekst == "Ta zakon določa pravila."
    assert g.artikelen[1].tekst == "Drugi člen."


def test_kies_nieuwste_npb():
    v = [{"id": 1, "naziv": "Osnovni"}, {"id": 3, "naziv": "NPB 10"}, {"id": 2, "naziv": "NPB 2"}]
    assert pisrs._kies_npb(v)["id"] == 3


def test_haal_op_gebruikt_kaart_en_details(monkeypatch):
    gezien = []
    kaart = {"data": {
        "evidencniPodatki": {"naslov": "Obligacijski zakonik (OZ)", "sop": "2001-01-4287"},
        "besedilo": {"npbVerzije": [{"id": 11, "naziv": "Osnovni"}, {"id": 22, "naziv": "NPB 4"}]},
    }}

    def haal(url):
        gezien.append(url)
        if "/zbirka/id/" in url:
            return json.dumps(kaart).encode()
        return (FIX / "si_oz.json").read_bytes()

    monkeypatch.setattr(pisrs, "_haal", haal)
    g = pisrs.haal_op("ZAKO1263")
    assert g.titel == "Obligacijski zakonik (OZ)" and g.versie == "NPB 4"
    assert len(g.artikelen) == 2
    assert gezien == [
        "https://pisrs.si/api/rezultat/zbirka/id/ZAKO1263",
        "https://pisrs.si/api/rezultat/neuradno-precisceno-besedilo/22/details",
    ]
    with pytest.raises(Ongewijzigd):
        pisrs.haal_op("ZAKO1263", bestaande_versie="NPB 4")


def test_geldende_zakoni_filtert_status_en_novelen():
    def haal(payload, cursor):
        if cursor != "*":
            return {"seznam": []}
        if payload is pisrs_register.ZOEK_VRSTA:
            return {"seznam": [
                {"zunanjiId": "ZAKO1263", "nazivAkta": "Obligacijski zakonik (OZ)",
                 "semafor": {"naziv": "Veljaven predpis"}},
                {"zunanjiId": "ZAKO4886", "nazivAkta": "Zakon o spremembi in dopolnitvi Obligacijskega zakonika (OZ-A)",
                 "semafor": {"naziv": "Veljaven predpis"}},
                {"zunanjiId": "ZAKO905", "nazivAkta": "Kazenski zakonik (KZ)",
                 "semafor": {"naziv": "Neveljaven predpis, ki se še uporablja"}},
            ], "nextCursorMark": "verder"}
        return {"seznam": [{"zunanjiId": "USTA1", "nazivAkta": "Ustava Republike Slovenije (URS)",
                            "semafor": {"naziv": "Veljaven predpis"}}], "nextCursorMark": None}

    assert pisrs_register.geldende_zakoni(haal) == {"ZAKO1263", "USTA1"}


def test_register_inventaris_en_citeren():
    wetten = [w for w in register.WETTEN if w.stelsel == "SI"]
    assert [(w.id, w.wet) for w in wetten][:2] == [("ZAKO1263", None), ("USTA1", "URS")]
    assert all(w.importer == "pisrs" for w in wetten)
    assert {w.wet for w in wetten if w.wet} <= set(artikelen.ANDERE_WETTEN["SI"])
    assert artikelen.citeer("SI", "131", None) == "art. 131 OZ"
    assert ("SI", "5", "ZGD-1") in {(r.stelsel, r.nummer, r.wet) for r in artikelen.herken("art. 5 ZGD-1")}
    assert ("SI", "3.a", "URS") in {(r.stelsel, r.nummer, r.wet) for r in artikelen.herken("art. 3.a URS")}

    inv = bronnen_wereld.per_code()["SI"]
    assert bronnen_wereld.status(inv) == "importer" and "PISRS" in inv.bron
    bron = gegevensbronnen.van("https://pisrs.si/pregledPredpisa?id=ZAKO1263")
    assert bron.stelsel == "SI" and gegevensbronnen.mag_importeren(bron.licentie_url or "https://pisrs.si/")


def test_dekking_si_tegen_register(monkeypatch):
    monkeypatch.setattr(pisrs_register, "geldende_zakoni", lambda: {"ZAKO1263", "USTA1"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"ZAKO1263"})
    with session() as s:
        r = dekking.meet(s, "SI")
        assert r.methode == "register"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert r.bron.startswith("PISRS")
        s.rollback()
