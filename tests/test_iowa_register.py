"""US-IA: lijst van alle hoofdstukken uit de titlelijsten, dekking en nachtronde (#563), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, iowa_register as ia, us_staten
from synoptikon.services import dekking

RIJ = "<tr {}>\n<td>Chapter {} - {}</td>\n<td><a href=\"/x\">Sections</a></td>\n</tr>\n"
PAGINA = {
    "I": RIJ.format("", "4", "CONSTRUCTION OF STATUTES") + RIJ.format("", "4A", "STATE BOARDS &amp; REVIEW")
    + RIJ.format("class='reservedChapterRow' style='display:none'", "6", "RESERVED") + RIJ.format("", "7", "GOVERNOR (Repealed)"),
    "XVI": RIJ.format("", "554", "UNIFORM COMMERCIAL CODE") + RIJ.format("", "714H", "Consumer Frauds"),
}


def haal(url):
    return PAGINA.get(url.rpartition("=")[2], "")


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(ia, "MINSTENS", 1)
    monkeypatch.setattr(ia, "TITELS", {})


def test_hoofdstukken_uit_de_titlelijsten(klein):
    uit = ia.hoofdstukken(haal)
    assert sorted(uit) == ["IA:4", "IA:4A", "IA:554", "IA:714H"]  # 6 is gereserveerd, 7 opgeheven
    assert uit["IA:4A"] == "Iowa Code title I, chapter 4A: State Boards & Review"
    assert uit["IA:714H"] == "Iowa Code title XVI, chapter 714H: Consumer Frauds"
    assert ia.TITELS == uit


def test_ids_passen_bij_us_staten(klein):
    for i in ia.hoofdstukken(haal):
        us_staten._splits(i)


def test_volgorde_is_numeriek(monkeypatch):
    monkeypatch.setattr(ia, "hoofdstukken", lambda: {"IA:554": "", "IA:10": "", "IA:10A": "", "IA:4": "", "IA:4A": ""})
    assert ia.aan_te_vullen() == ["IA:4", "IA:4A", "IA:10", "IA:10A", "IA:554"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(ia, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 4 hoofdstukken"):
        ia.hoofdstukken(haal)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-IA" in dekking.REGISTERS and "US-IA" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("US-IA")
    assert lijst is ia.aan_te_vullen


def test_leeg_hoofdstuk_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("Iowa 4: geen sections gevonden")

    monkeypatch.setattr(us_staten, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-IA")[1]("IA:4") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(us_staten, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-IA")[1]("IA:4")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(ia, "TITELS", {"IA:554": "Iowa Code title XVI, chapter 554: Uniform Commercial Code"})
    gezien = []
    monkeypatch.setattr(us_staten, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-IA")[1]("IA:554")
    assert gezien == [("IA:554", "Iowa Code title XVI, chapter 554: Uniform Commercial Code")]
