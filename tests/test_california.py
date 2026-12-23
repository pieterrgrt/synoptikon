"""US-CA: PUBINFO-parser met echte kleine fixtures, zonder netwerk in de tests."""
import json
from datetime import date
from pathlib import Path

import httpx

from synoptikon.db import session

FIX = Path(__file__).parent / "fixtures"


def _fixture() -> bytes:
    return (FIX / "ca_codes_kort.zip").read_bytes()


def test_california_parse_civil_code_met_pad_en_volgorde():
    from synoptikon.importers import california

    g = california.parse(_fixture(), "CIV")
    assert (g.wet_id, g.titel, g.versie, g.ruw_extensie) == ("CIV", "California Civil Code", "2026-12-05", "zip")
    assert [a.nummer for a in g.artikelen] == ["1", "1542"]
    eerste, release = g.artikelen
    assert eerste.pad == "TITLE OF THE ACT"
    assert "The Civil Code of the State of California" in eerste.tekst
    assert release.pad == ("DIVISION 3. OBLIGATIONS › PART 1. OBLIGATIONS IN GENERAL › "
                           "TITLE 4. EXTINCTION OF OBLIGATIONS › CHAPTER 6. Release")
    assert release.tekst.startswith("A general release does not extend to claims")
    assert "[" not in release.pad  # artikelbereiken horen niet in elke herhaling van een kop


def test_california_parse_commercial_en_civil_procedure():
    from synoptikon.importers import california

    com = california.parse(_fixture(), "COM")
    assert [a.nummer for a in com.artikelen] == ["1101"]
    assert com.artikelen[0].tekst == "This code may be cited as the Uniform Commercial Code."
    assert com.artikelen[0].pad.startswith("DIVISION 1. GENERAL PROVISIONS › CHAPTER 1.")
    ccp = california.parse(_fixture(), "CCP")
    assert [a.nummer for a in ccp.artikelen] == ["1"]
    assert ccp.artikelen[0].pad == "TITLE OF ACT"
    assert "Part I. Of Courts of Justice. II. Of Civil Actions." in ccp.artikelen[0].tekst


def test_california_haal_op_streamt_de_nieuwste_volledige_zip(monkeypatch):
    from synoptikon.importers import california

    gezien = []

    def antwoord(request):
        gezien.append((request.method, str(request.url)))
        if str(request.url) == california.INDEX:
            html = '<a href="pubinfo_2025.zip">oud</a><a href="pubinfo_daily_Sun.zip">dag</a><a href="pubinfo_2027.zip">nieuw</a>'
            return httpx.Response(200, text=html)
        assert str(request.url) == california.INDEX + "pubinfo_2027.zip"
        return httpx.Response(200, content=_fixture())

    monkeypatch.setattr(california, "_BEWAARD", {})
    monkeypatch.setattr(california, "client",
                        lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord), **kw))
    g = california.haal_op("CIV")
    assert [a.nummer for a in g.artikelen] == ["1", "1542"]
    assert g.bron_url == california.INDEX + "pubinfo_2027.zip"
    assert gezien == [("GET", california.INDEX), ("GET", california.INDEX + "pubinfo_2027.zip")]
    california.haal_op("CIV")  # binnen dezelfde ronde: de zip niet opnieuw
    assert gezien[2:] == [("GET", california.INDEX)]


def test_california_register_stelsel_bron_en_bol():
    from synoptikon.importers import bronnen_wereld
    from synoptikon.importers.register import WETTEN
    from synoptikon.seed.regios import VOORSTEL_PER_TAAL
    from synoptikon.seed.stelsels import SOORT
    from synoptikon.services import bibliotheek, gegevensbronnen as gb

    ca = [w for w in WETTEN if w.stelsel == "US-CA"]
    assert [(w.id, w.wet, w.importer) for w in ca] == [
        ("CIV", None, "california"), ("COM", "Cal. Com. Code", "california"),
        ("CCP", "Cal. Civ. Proc. Code", "california"),
    ]
    assert all(w.systematiek for w in ca)
    assert SOORT["US-CA"] == "deelstaat"
    assert bronnen_wereld.status(bronnen_wereld.per_code()["US-CA"]) == "importer"
    assert all("US-CA" not in codes for codes in VOORSTEL_PER_TAAL.values())
    assert bibliotheek.bol()["landen"]["US-CA"]
    assert (Path(__file__).parent.parent / "synoptikon" / "static" / "vlaggen" / "us-ca.svg").exists()
    b = gb.van(california_url := "https://downloads.leginfo.legislature.ca.gov/pubinfo_2027.zip")
    assert b is not None and b.stelsel == "US-CA" and b.hergebruik == "onbekend"
    assert gb.mag_importeren(california_url)


def test_california_citeerregels_zijn_niet_dubbel():
    from synoptikon.services.artikelen import citeer, herken

    def een(tekst):
        (r,) = herken(tekst)
        return r.stelsel, r.nummer, r.wet

    assert een("Cal. Civ. Code § 1542") == ("US-CA", "1542", None)
    assert een("Cal. Com. Code § 1101") == ("US-CA", "1101", "Cal. Com. Code")
    assert een("Cal. Civ. Proc. Code § 1") == ("US-CA", "1", "Cal. Civ. Proc. Code")
    assert citeer("US-CA", "1542") == "Cal. Civ. Code § 1542"
    assert citeer("US-CA", "1101", "Cal. Com. Code") == "Cal. Com. Code § 1101"


def test_california_dekking_tegen_codes_tabel(monkeypatch):
    from synoptikon.importers import california_register
    from synoptikon.services import dekking

    monkeypatch.setattr(california_register, "geldende_codes", lambda: {"CIV", "COM", "CCP", "PEN"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"CIV", "COM"})
    with session() as s:
        r = dekking.meet(s, "US-CA")
        assert r.methode == "register"
        assert (r.totaal, r.aanwezig) == (4, 2)
        assert json.loads(r.ontbrekend) == ["CCP", "PEN"]
        s.rollback()


def test_california_kiest_de_geldende_van_twee_versies():
    from synoptikon.importers import california as ca

    def rij(nummer, versie_id, historie):
        r = [""] * 18
        r[2], r[7], r[13] = nummer, versie_id, historie
        return r

    secties = [
        rij("2924d.", "later", "Repealed and added. Operative January 1, 2031, by its own provisions."),
        rij("2924d.", "nu", "Effective January 1, 2027. Repealed as of January 1, 2031."),
        rij("527.85.", "nu2", "Inoperative July 1, 2029, by its own provisions."),
        rij("527.85.", "later2", "Operative July 1, 2029, by its own provisions."),
        rij("1181.1.", "nu3", "Conditionally repealed as prescribed by its own provisions."),
        rij("1181.1.", "misschien", "Conditionally operative as prescribed by its own provisions."),
        rij("1.", "enig", "Section operative January 1, 2031."),
    ]
    assert ca._geldende_versies(secties, date(2026, 12, 23)) == {"nu", "nu2", "nu3", "enig"}
    assert ca._geldende_versies(secties, date(2031, 6, 1)) == {"later", "later2", "nu3", "enig"}
