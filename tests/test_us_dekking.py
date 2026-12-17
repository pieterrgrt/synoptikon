"""Dekking van de US: titels van de US Code tegen het register van uscode.house.gov."""
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import uscode_titels
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_uscode_titels_uit_downloadpagina():
    html = (FIX / "uscode_download.html").read_text()
    assert uscode_titels.titels(html) == {"usc1", "usc5a", "usc42"}


def test_us_dekking_tegen_register(monkeypatch):
    monkeypatch.setattr(uscode_titels, "titels", lambda html=None: {"usc1", "usc5a", "usc42"})
    with session() as s:
        r = dekking.meet(s, "US")
        assert r.methode == "register"
        assert r.totaal == 3
        s.rollback()
