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

    assert riigiteataja_register.geldende_seadused(haal, per_pagina=2) == {"111": "111", "333": "333"}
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


# --- volledig register (#468) -------------------------------------------------------------

def _ee_xml(sisu: str) -> bytes:
    return ('<oigusakt xmlns="tyviseadus_1_10.02.2010"><aktinimi><nimi><pealkiri>Proov</pealkiri></nimi></aktinimi>'
            f"<sisu>{sisu}</sisu></oigusakt>").encode()


def test_ingevoegde_en_ingetrokken_paragraaf():
    g = riigiteataja.parse(_ee_xml(
        "<paragrahv><paragrahvNr>22</paragrahvNr><loige><kuvatavNr><![CDATA[(1<sup>1</sup>)]]></kuvatavNr>"
        "<sisuTekst><tavatekst>Kord § 5<![CDATA[<sup>2</sup>]]> alusel.</tavatekst></sisuTekst></loige></paragrahv>"
        '<paragrahv><paragrahvNr ylaIndeks="1">22</paragrahvNr><paragrahvPealkiri>Märge</paragrahvPealkiri><muutmismarge>'
        "<tavatekst>Kehtetu - </tavatekst><avaldamismarge><RTosa>RT I</RTosa><avaldamineKuupaev>2016-12-21</avaldamineKuupaev>"
        "<RTartikkel>1</RTartikkel></avaldamismarge><joustumine>2018-03-01</joustumine></muutmismarge></paragrahv>"
        '<paragrahv><paragrahvNr kehtiv="0">23</paragrahvNr><sisuTekst><tavatekst> </tavatekst></sisuTekst></paragrahv>'), "1")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [
        ("22", "(1¹) Kord § 5² alusel."), ("22^1", "[Kehtetu – RT I, 21.12.2016, 1 – jõust. 01.03.2018]")]


def test_wet_zonder_paragrafen_en_vervolg_in_html():
    allkiri = "<HTMLKonteiner><![CDATA[<table><tr><td>&#160;</td><td><b>Riigikogu esimees Ene ERGMA</b></td></tr></table>]]></HTMLKonteiner>"
    g = riigiteataja.parse(_ee_xml(
        f"<sisuTekst><HTMLKonteiner><![CDATA[<p>Teha <a href='x'>lisaprotokolli</a>\n deklaratsioon.</p>]]></HTMLKonteiner>{allkiri}</sisuTekst>"), "1")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("Tekst", "Teha lisaprotokolli deklaratsioon.")]
    aanhef = "<preambul><tavatekst>Ratifitseerida leping.</tavatekst></preambul>"
    assert [(a.nummer, a.tekst) for a in riigiteataja.parse(_ee_xml(aanhef), "1").artikelen] == [("Tekst", "Ratifitseerida leping.")]
    g = riigiteataja.parse(_ee_xml(
        f"{aanhef}<paragrahv><paragrahvNr>2</paragrahvNr><paragrahvPealkiri>Deklaratsioonid:</paragrahvPealkiri></paragrahv>"
        "<sisuTekst><HTMLKonteiner><![CDATA[<p>1) esimene;</p>]]></HTMLKonteiner><HTMLKonteiner><![CDATA[<p>2) teine.</p>"
        "<p>Õiend<br/>Akt korrastatud.</p>]]></HTMLKonteiner></sisuTekst>"), "1")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("Preambul", "Ratifitseerida leping."), ("2", "1) esimene;\n2) teine.")]


def test_sleutel_is_de_groep_en_kernwetten_houden_hun_aktnummer():
    rijen = [{"id": 109072026055, "groupId": 1000822, "reportStatus": "KEHTIV"},
             {"id": 999999999999, "groupId": 153569, "reportStatus": "KEHTIV"}]  # nieuwe consolidatie van het VÕS
    assert riigiteataja_register.geldende_seadused(lambda o: {"results": rijen}) == {
        "1000822": "109072026055", "104122026017": "999999999999"}
    assert set(riigiteataja_register.KERN.values()) == {w.id for w in register.WETTEN if w.stelsel == "EE"}


def test_index_in_een_verwijzing():
    assert _herken("§ 14¹ VÕS") == [("EE", "14^1", "VÕS")] == _herken("§ 14^1 VÕS")
