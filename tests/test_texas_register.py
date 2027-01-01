"""US-TX: lijst van alle hoofdstukken uit de zips per wetboek, dekking en nachtronde (#519), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, texas_register as tx, us_staten
from synoptikon.services import dekking

CODES = [{"code": "CN", "CodeName": "The Texas Constitution"},
         {"code": "BC", "CodeName": "Business & Commerce Code"},
         {"code": "I1", "CodeName": "Insurance Code (Not Codified)"},
         {"code": "ED", "CodeName": "Education Code"}]
NAMEN = {"CN": ["cn.1.htm"],
         "BC": ["bc.2.htm", "bc.101.htm", "bc.17.htm", "bc.121.v2.htm", "bc.5a.htm", "bc.9-old.htm", "bc.toc.htm", "bc.3.txt"],
         "I1": ["i1.1.htm"], "ED": ["ed.4.htm", "ed.51-old.htm"]}


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(tx, "MINSTENS", 1)
    monkeypatch.setattr(tx, "TITELS", {})


def test_hoofdstukken_alleen_echte_hoofdstukken(klein):
    uit = tx.hoofdstukken(CODES, NAMEN.__getitem__)
    assert sorted(uit) == ["TX:BC.101", "TX:BC.17", "TX:BC.2", "TX:BC.5A", "TX:ED.4"]
    assert uit["TX:BC.2"] == "Texas Business & Commerce Code, chapter 2"
    assert tx.TITELS == uit


def test_volgorde_is_per_wetboek_en_numeriek(klein, monkeypatch):
    monkeypatch.setattr(tx, "hoofdstukken", lambda: {"TX:BC.101": "", "TX:BC.17": "", "TX:BC.2": "", "TX:BC.5A": "", "TX:AG.1": ""})
    assert tx.aan_te_vullen() == ["TX:AG.1", "TX:BC.2", "TX:BC.5A", "TX:BC.17", "TX:BC.101"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(tx, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 5 hoofdstukken"):
        tx.hoofdstukken(CODES, NAMEN.__getitem__)


def test_oude_versies_zijn_geen_geldig_id():
    with pytest.raises(ValueError):
        us_staten._splits("TX:BC.2.V2")


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-TX" in dekking.REGISTERS and "US-TX" in bijwerken.AANVULLEN_STELSELS
    lijst, haal = bijwerken._aanvullen_bron("US-TX")
    assert lijst is tx.aan_te_vullen


def test_opgeheven_hoofdstuk_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("Texas BC.5: geen sections gevonden")

    monkeypatch.setattr(us_staten, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-TX")[1]("TX:BC.5") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(us_staten, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-TX")[1]("TX:BC.5")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(tx, "TITELS", {"TX:BC.2": "Texas Business & Commerce Code, chapter 2"})
    gezien = []
    monkeypatch.setattr(us_staten, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-TX")[1]("TX:BC.2")
    assert gezien == [("TX:BC.2", "Texas Business & Commerce Code, chapter 2")]
