"""EN, SC en GB-NIR: dekkingsmeting tegen de Atom-feeds van legislation.gov.uk."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import legislation_uk_register as uk_register
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def _lezer(paren: dict[str, Path]):
    def haal(url: str) -> str:
        return paren[url].read_text()
    return haal


def test_ukpga_feed_pagineert():
    paren = {
        "https://www.legislation.gov.uk/ukpga/data.feed": FIX / "legislation_uk_ukpga_p1.feed",
        "https://www.legislation.gov.uk/ukpga/data.feed?page=2": FIX / "legislation_uk_ukpga_p2.feed",
    }
    ids = uk_register.geldende_wetten("EN", _lezer(paren))
    assert ids == {"ukpga/2026/31", "ukpga/2026/30", "ukpga/2026/29", "ukpga/2026/28"}


def test_asp_feed():
    ids = uk_register.geldende_wetten("SC", _lezer({
        "https://www.legislation.gov.uk/asp/data.feed": FIX / "legislation_uk_asp.feed",
    }))
    assert ids == {"asp/2026/19", "asp/2026/18"}


def test_nia_en_nisi_feeds():
    ids = uk_register.geldende_wetten("GB-NIR", _lezer({
        "https://www.legislation.gov.uk/nia/data.feed": FIX / "legislation_uk_nia.feed",
        "https://www.legislation.gov.uk/nisi/data.feed": FIX / "legislation_uk_nisi.feed",
    }))
    assert ids == {"nia/2026/11", "nia/2026/10", "nisi/1989/2405", "nisi/1996/1919"}


def test_crawl_delay_van_legislation_gov_uk():
    from synoptikon.importers import http

    assert http.HOST_TUSSENTIJD["www.legislation.gov.uk"] == 5.0


def test_dekking_en_tegen_register(monkeypatch):
    monkeypatch.setattr(uk_register, "geldende_wetten", lambda st: {"ukpga/1979/54", "ukpga/2015/15"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"ukpga/1979/54"})
    with session() as s:
        r = dekking.meet(s, "EN")
        assert r.methode == "beste_bron"
        assert "ukpga" in r.bron and "extent" in r.bron
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["ukpga/2015/15"]
        s.rollback()


def test_dekking_sc_tegen_register(monkeypatch):
    monkeypatch.setattr(uk_register, "geldende_wetten", lambda st: {"asp/2000/4", "asp/2006/2"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"asp/2006/2"})
    with session() as s:
        r = dekking.meet(s, "SC")
        assert r.methode == "beste_bron"
        assert "asp" in r.bron and "extent" in r.bron
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["asp/2000/4"]
        s.rollback()


def test_dekking_gb_nir_tegen_register(monkeypatch):
    monkeypatch.setattr(uk_register, "geldende_wetten", lambda st: {"nia/2016/18", "nisi/1989/2405"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"nisi/1989/2405"})
    with session() as s:
        r = dekking.meet(s, "GB-NIR")
        assert r.methode == "beste_bron"
        assert "nia" in r.bron and "nisi" in r.bron and "extent" in r.bron
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["nia/2016/18"]
        s.rollback()
