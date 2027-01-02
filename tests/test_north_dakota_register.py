"""US-ND: lijst van alle hoofdstukken uit de lijst van de wetgever, dekking en nachtronde (#564), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, northdakota_register as nd, us_staten
from synoptikon.services import dekking

PAGINA = """
<details><summary><h2>Title 1 - General Provisions</h2></summary>
<details><summary><h3>Chapter 1-01 - General Principles and Definitions</h3></summary><table></table></details>
</details>
<details><summary><h2>Title 2 - Aeronautics</h2></summary>
<a class="no-items" href="/cencode/t02c01.pdf">Chapter 2-01 - Regulation [Repealed]</a>
<details><summary><h3>Chapter 2-02 - Airports &amp; Landing   Fields</h3></summary><table></table></details>
</details>
<details><summary><h2>Title 4.1 - Agriculture</h2></summary>
<a class="no-items" href="/cencode/t04.1c76.pdf">Chapters 4.1-76 Through 4.1-82 are Reserved</a>
<details><summary><h3>Chapter 4.1-01 - General Provisions</h3></summary><table></table></details>
</details>
<details><summary><h2>Title 41 - Uniform Commercial Code</h2></summary>
<details><summary><h3>Chapter 41-02 - Sales</h3></summary><table></table></details>
</details>
"""


def haal(url):
    assert url == nd.URL
    return PAGINA


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(nd, "MINSTENS", 1)
    monkeypatch.setattr(nd, "TITELS", {})


def test_hoofdstukken_uit_de_lijst(klein):
    uit = nd.hoofdstukken(haal)
    assert sorted(uit) == ["ND:1-01", "ND:2-02", "ND:4.1-01", "ND:41-02"]  # 2-01 is opgeheven, 4.1-76 gereserveerd
    assert uit["ND:2-02"] == "North Dakota Century Code title 2, chapter 2-02: Airports & Landing Fields"
    assert uit["ND:4.1-01"] == "North Dakota Century Code title 4.1, chapter 4.1-01: General Provisions"
    assert nd.TITELS == uit


def test_ids_passen_bij_us_staten(klein):
    for i in nd.hoofdstukken(haal):
        us_staten._splits(i)


def test_volgorde_is_numeriek(monkeypatch):
    monkeypatch.setattr(nd, "hoofdstukken", lambda: {"ND:41-02": "", "ND:9-03": "", "ND:10-19.1": "", "ND:4.1-01": "", "ND:4-01": "", "ND:10-19": ""})
    assert nd.aan_te_vullen() == ["ND:4-01", "ND:4.1-01", "ND:9-03", "ND:10-19", "ND:10-19.1", "ND:41-02"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(nd, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 4 hoofdstukken"):
        nd.hoofdstukken(haal)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-ND" in dekking.REGISTERS and "US-ND" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("US-ND")
    assert lijst is nd.aan_te_vullen


def test_leeg_hoofdstuk_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("North Dakota 2-02: geen sections gevonden")

    monkeypatch.setattr(us_staten, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-ND")[1]("ND:2-02") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(us_staten, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-ND")[1]("ND:2-02")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(nd, "TITELS", {"ND:41-02": "North Dakota Century Code title 41, chapter 41-02: Sales"})
    gezien = []
    monkeypatch.setattr(us_staten, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-ND")[1]("ND:41-02")
    assert gezien == [("ND:41-02", "North Dakota Century Code title 41, chapter 41-02: Sales")]


@pytest.mark.parametrize("deel,pdf", [("9-03", "t09c03"), ("4.1-01", "t04-1c01"), ("10-19.1", "t10c19-1"), ("57-39.4", "t57c39-4"), ("41-02", "t41c02")])
def test_pdf_adres_volgt_de_bron(deel, pdf):
    assert us_staten.STATEN["ND"].urls(deel, 2027) == f"https://ndlegis.gov/cencode/{pdf}.pdf"
