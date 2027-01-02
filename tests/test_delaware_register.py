"""US-DE: lijst van alle hoofdstukken uit de titlepagina's, dekking en nachtronde (#553), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, delaware_register as de, delcode
from synoptikon.services import dekking


def _rij(pad, kop):
    return f'<div class="title-links"><a href="{pad}">\n  {kop}</a></div>'


TOC = ('<a href="title1/index.html">Title 1</a><a href="title6/index.html">Title 6</a>'
       '<a href="title6/index.html">dubbel</a><a href="constitution/index.html">Constitution</a>')
TITLES = {
    de.BASIS + "/title1/index.html": _rij("../title1/c001/index.html", "Chapter 1. DELAWARE CODE")
        + _rij("../title1/c008/index.html", "Chapter 8. Standard Time [Effective upon meeting the contingency in 82 Del. Laws, c. 193, § 5]")
        + _rij("../title1/c010/index.html", "Chapter 10. [Repealed].")
        + _rij("../title1/c011/index.html", "Chapter 11. [Reserved.]"),
    de.BASIS + "/title6/index.html": _rij("../title6/c002a/index.html", "Article 2A. Leases")
        + _rij("../title6/c002/index.html", "Article 2. Sales")
        + _rij("../title6/c006/index.html", "Article 6. Bulk Transfers [Repealed].")
        + _rij("../title6/c009a/index.html", "Chapter 9A. [Omitted.]")
        + _rij("../title6/c012/index.html", "Article 12. Controllable Electronic Records")
        + _rij("../title6/c012_1/index.html", "Chapter 12. DELAWARE FALSE CLAIMS AND REPORTING ACT")
        + _rij("../title6/c012b/index.html", "Chapter 12B. COMPUTER SECURITY BREACHES")
        + _rij("../title6/c020/index.html", "Chapter 20. Expired Law [Expired]")
        + _rij("../title6/c029_1/index.html", "Chapter 29. Oud [Effective until Jan. 1, 2014, but see § 2914]")
        + _rij("../title6/c029/index.html", "Chapter 29. Apportionment [Effective Jan. 1, 2014, but see § 2914]"),
}


def haal(url):
    return TOC if url == de.TOC else TITLES[url]


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(de, "MINSTENS", 1)
    monkeypatch.setattr(de, "TITELS", {})


def test_hoofdstukken_zonder_de_opgeheven(klein):
    uit = de.hoofdstukken(haal)
    assert sorted(uit) == ["1/1", "1/8", "6/12", "6/12B", "6/12_1", "6/2", "6/29", "6/2A"]
    assert uit["6/2A"] == "Del. Code title 6, ch. 2A: Leases"
    assert uit["6/12_1"] == "Del. Code title 6, ch. 12: DELAWARE FALSE CLAIMS AND REPORTING ACT"
    assert de.TITELS == uit


def test_ids_passen_bij_delcode(klein):
    for i in de.hoofdstukken(haal):
        delcode._hoofdstukpad(i)
    assert delcode._hoofdstukpad("8/1") == "title8/c001"
    assert delcode._hoofdstukpad("6/2A") == "title6/c002A"
    assert delcode._hoofdstukpad("6/12_1") == "title6/c012_1"


def test_volgorde_is_per_title_en_numeriek(klein, monkeypatch):
    monkeypatch.setattr(de, "hoofdstukken", lambda: {"6/29": "", "6/12B": "", "1/8": "", "6/2A": "", "6/2": "", "6/12_1": "", "6/12": "", "1/1": ""})
    assert de.aan_te_vullen() == ["1/1", "1/8", "6/2", "6/2A", "6/12", "6/12_1", "6/12B", "6/29"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(de, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 8 hoofdstukken"):
        de.hoofdstukken(haal)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-DE" in dekking.REGISTERS and "US-DE" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("US-DE")
    assert lijst is de.aan_te_vullen


def test_leeg_of_opgeheven_hoofdstuk_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError(f"Delaware Code {i}: geen sections gevonden")

    monkeypatch.setattr(delcode, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-DE")[1]("6/3") is None

    monkeypatch.setattr(delcode, "haal_op", lambda i, titel=None: Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    assert bijwerken._aanvullen_bron("US-DE")[1]("6/3") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(delcode, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-DE")[1]("6/3")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(de, "TITELS", {"6/2A": "Leases"})
    gezien = []
    monkeypatch.setattr(delcode, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-DE")[1]("6/2A")
    assert gezien == [("6/2A", "Leases")]
