"""US-WA: lijst van alle hoofdstukken uit de mappen van de wetgever, dekking en nachtronde (#520), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, us_staten, washington_register as wa
from synoptikon.services import dekking

ROOT = ('<A HREF="/law/">[To Parent Directory]</A><A HREF="/law/RCW/Images/">Images</A>'
        '<A HREF="/law/RCW/RCW%20%20%204%20%20TITLE/">RCW   4  TITLE</A>'
        '<A HREF="/law/RCW/RCW%20%2062A%20TITLE/">RCW  62A TITLE</A>')
TITLES = {
    "/law/RCW/RCW%20%20%204%20%20TITLE/": '<A HREF="/law/RCW/">[To Parent Directory]</A>'
        '<A HREF="/law/RCW/RCW%20%20%204%20%20TITLE/RCW%20%20%204%20%20TITLE/">RCW   4  TITLE</A>'
        '<A HREF="/law/RCW/RCW%20%20%204%20%20TITLE/RCW%20%20%204.%2016%20CHAPTER/">RCW   4. 16 CHAPTER</A>'
        '<A HREF="/law/RCW/RCW%20%20%204%20%20TITLE/RCW%20%20%204.%20%205%20%20CHAPTER/">RCW   4.  5  CHAPTER</A>',
    "/law/RCW/RCW%20%2062A%20TITLE/": '<A HREF="/law/RCW/">[To Parent Directory]</A>'
        '<A HREF="/law/RCW/RCW%20%2062A%20TITLE/RCW%20%2062A%20%20TITLE/">RCW  62A  TITLE</A>'
        '<A HREF="/law/RCW/RCW%20%2062A%20TITLE/RCW%20%2062A.%20%202A%20CHAPTER/">RCW  62A.  2A CHAPTER</A>'
        '<A HREF="/law/RCW/RCW%20%2062A%20TITLE/RCW%20%2062A.%209A%20CHAPTER/">RCW  62A.  9A CHAPTER</A>',
}


def haal(pad):
    return ROOT if pad == wa.RCW else TITLES[pad]


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(wa, "MINSTENS", 1)
    monkeypatch.setattr(wa, "TITELS", {})


def test_hoofdstukken_alleen_echte_hoofdstukken(klein):
    uit = wa.hoofdstukken(haal)
    assert sorted(uit) == ["WA:4.16", "WA:4.5", "WA:62A.2A", "WA:62A.9A"]
    assert uit["WA:4.5"] == "RCW 4.5"
    assert wa.TITELS == uit


def test_ids_passen_bij_us_staten(klein):
    for i in wa.hoofdstukken(haal):
        us_staten._splits(i)


def test_volgorde_is_per_title_en_numeriek(klein, monkeypatch):
    monkeypatch.setattr(wa, "hoofdstukken", lambda: {"WA:62A.9A": "", "WA:4.16": "", "WA:4.5": "", "WA:9A.36": "", "WA:62A.2": ""})
    assert wa.aan_te_vullen() == ["WA:4.5", "WA:4.16", "WA:9A.36", "WA:62A.2", "WA:62A.9A"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(wa, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 4 hoofdstukken"):
        wa.hoofdstukken(haal)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-WA" in dekking.REGISTERS and "US-WA" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("US-WA")
    assert lijst is wa.aan_te_vullen


def test_opgeheven_hoofdstuk_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("RCW 4.5 staat niet in de map")

    monkeypatch.setattr(us_staten, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-WA")[1]("WA:4.5") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(us_staten, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-WA")[1]("WA:4.5")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(wa, "TITELS", {"WA:4.5": "RCW 4.5"})
    gezien = []
    monkeypatch.setattr(us_staten, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-WA")[1]("WA:4.5")
    assert gezien == [("WA:4.5", "RCW 4.5")]
