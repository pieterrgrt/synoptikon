"""US-CT: lijst van alle hoofdstukken uit de titlepagina's, dekking en nachtronde (#539), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, connecticut_register as ct, us_staten
from synoptikon.services import dekking

TITELS = '<a href="title_01.htm">Title 1</a> <a href="title_42a.htm">Title 42a</a> <a href="title_01.htm">Title 1</a>'
RIJ = ('<td class="left_40pct"><a class="toc_ch_link" href="{}.htm">X</a> <span class="toc_rng_secs">Secs. 1-1</span></td>\n'
       '<td><a class="toc_ch_link" href="{}.htm">{}</a>{}</td>\n')
PAGINA = {
    "title_01.htm": RIJ.format("chap_001", "chap_001", "Construction of Statutes &amp; Rules", "")
    + RIJ.format("chap_007", "chap_007", "Power of Attorney", " (<i>Repealed</i>)")
    + RIJ.format("chap_007a", "chap_007a", "Springing", ""),
    "title_42a.htm": RIJ.format("art_002", "art_002", "Sales", "") + RIJ.format("art_002a", "art_002a", "Leases", ""),
}


def haal(url):
    naam = url.rpartition("/")[2]
    return TITELS if naam == "titles.htm" else PAGINA[naam]


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(ct, "MINSTENS", 1)
    monkeypatch.setattr(ct, "TITELS", {})


def test_hoofdstukken_uit_de_titlepagina(klein):
    uit = ct.hoofdstukken(haal)
    assert sorted(uit) == ["CT:art_002", "CT:art_002a", "CT:chap_001", "CT:chap_007a"]  # chap_007 is opgeheven
    assert uit["CT:chap_001"] == "Conn. Gen. Stat. title 01, chapter 1: Construction of Statutes & Rules"
    assert uit["CT:art_002a"] == "Conn. Gen. Stat. title 42a, article 2a: Leases"
    assert ct.TITELS == uit


def test_ids_passen_bij_us_staten(klein):
    for i in ct.hoofdstukken(haal):
        us_staten._splits(i)


def test_volgorde_is_numeriek(monkeypatch):
    monkeypatch.setattr(ct, "hoofdstukken", lambda: {"CT:chap_742": "", "CT:chap_010": "", "CT:chap_010a": "", "CT:art_009": "", "CT:chap_001": ""})
    assert ct.aan_te_vullen() == ["CT:chap_001", "CT:art_009", "CT:chap_010", "CT:chap_010a", "CT:chap_742"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(ct, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 4 hoofdstukken"):
        ct.hoofdstukken(haal)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-CT" in dekking.REGISTERS and "US-CT" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("US-CT")
    assert lijst is ct.aan_te_vullen


def test_opgeheven_hoofdstuk_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("Connecticut chap_007: geen sections gevonden")

    monkeypatch.setattr(us_staten, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-CT")[1]("CT:chap_007") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(us_staten, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-CT")[1]("CT:chap_007")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(ct, "TITELS", {"CT:chap_742": "Conn. Gen. Stat. title 42, chapter 742: Consumer Contracts"})
    gezien = []
    monkeypatch.setattr(us_staten, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-CT")[1]("CT:chap_742")
    assert gezien == [("CT:chap_742", "Conn. Gen. Stat. title 42, chapter 742: Consumer Contracts")]
