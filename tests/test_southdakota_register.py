"""US-SD: lijst van alle hoofdstukken uit de sitemap, dekking en nachtronde (#538), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, southdakota_register as sd, us_staten
from synoptikon.services import dekking

PAGINA = ('<url><loc>https://sdlegislature.gov/Statutes/{}</loc><lastmod>2023-05-22</lastmod><PageMap><DataObject type="document">'
          '<Attribute name="title" value="Codified Law {}" /><Attribute name="description" value="{}" /></DataObject></PageMap></url>')
XML1 = ("<urlset>" + PAGINA.format("1", "1", "STATE AFFAIRS") + PAGINA.format("1-1", "1-1", "STATE SOVEREIGNTY &amp; JURISDICTION")
        + PAGINA.format("1-1-1", "1-1-1", "Section") + PAGINA.format("1-1A", "1-1A", "UNCONSTITUTIONAL ACTIONS")
        + PAGINA.format("23A-A", "23A-A", "Onbruikbaar") + PAGINA.format("57A-2", "57A-2", "SALES [REPEALED]") + "</urlset>")
XML2 = "<urlset>" + PAGINA.format("62-9", "62-9", "WORKERS") + "</urlset>"


def haal(url, stuk=7):
    xml = XML1 if url.endswith(".1.xml") else XML2
    return (xml[i:i + stuk] for i in range(0, len(xml), stuk))  # kleine stukken: adressen vallen over de grens


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(sd, "MINSTENS", 1)
    monkeypatch.setattr(sd, "TITELS", {})


def test_hoofdstukken_uit_beide_delen(klein):
    uit = sd.hoofdstukken(haal)
    assert sorted(uit) == ["SD:1-1", "SD:1-1A", "SD:57A-2", "SD:62-9"]  # geen title, section of 23A-A
    assert uit["SD:1-1"] == "SDCL 1-1: STATE SOVEREIGNTY & JURISDICTION"
    assert sd.TITELS == uit


def test_ids_passen_bij_us_staten(klein):
    for i in sd.hoofdstukken(haal):
        us_staten._splits(i)


def test_volgorde_is_numeriek(monkeypatch):
    monkeypatch.setattr(sd, "hoofdstukken", lambda: {"SD:57A-2": "", "SD:1-10": "", "SD:1-2": "", "SD:1-2A": "", "SD:9-1": ""})
    assert sd.aan_te_vullen() == ["SD:1-2", "SD:1-2A", "SD:1-10", "SD:9-1", "SD:57A-2"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(sd, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 4 hoofdstukken"):
        sd.hoofdstukken(haal)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-SD" in dekking.REGISTERS and "US-SD" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("US-SD")
    assert lijst is sd.aan_te_vullen


def test_opgeheven_hoofdstuk_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("South Dakota 1-4: geen sections gevonden")

    monkeypatch.setattr(us_staten, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-SD")[1]("SD:1-4") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(us_staten, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-SD")[1]("SD:1-4")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(sd, "TITELS", {"SD:57A-2": "SDCL 57A-2: SALES"})
    gezien = []
    monkeypatch.setattr(us_staten, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-SD")[1]("SD:57A-2")
    assert gezien == [("SD:57A-2", "SDCL 57A-2: SALES")]
