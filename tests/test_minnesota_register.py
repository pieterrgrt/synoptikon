"""US-MN: lijst van alle hoofdstukken uit de Table of Chapters, dekking en nachtronde (#521), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, minnesota_register as mn, us_staten
from synoptikon.services import dekking

DEEL = "https://www.revisor.mn.gov/statutes/part/"
TOC = (f'<a href="{DEEL}JURISDICTION%252C+CIVIL+DIVISIONS">1 - 2A</a><a href="{DEEL}COMMERCE">325D - 336</a>'
       f'<a href="{DEEL}COMMERCE">dubbel</a><a href="/statutes/2026/document/misc/Preface/">Preface</a>')
DELEN = {
    DEEL + "JURISDICTION%252C+CIVIL+DIVISIONS": '<td><a href="https://www.revisor.mn.gov/statutes/cite/1">1</a></td>'
        '<td><a href="https://www.revisor.mn.gov/statutes/cite/2A">2A</a></td>',
    DEEL + "COMMERCE": '<td><a href="https://www.revisor.mn.gov/statutes/cite/325D">325D</a></td>'
        '<td><a href="/statutes/cite/336">336</a></td><a href="/statutes/cite/336.2">336.2</a>',
}


def haal(url):
    return TOC if url == mn.TOC else DELEN[url]


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(mn, "MINSTENS", 1)
    monkeypatch.setattr(mn, "TITELS", {})


def test_hoofdstukken_uit_alle_delen(klein):
    uit = mn.hoofdstukken(haal)
    assert sorted(uit) == ["MN:1", "MN:2A", "MN:325D", "MN:336"]
    assert uit["MN:336"] == "Minn. Stat. ch. 336"
    assert mn.TITELS == uit


def test_ids_passen_bij_us_staten(klein):
    for i in mn.hoofdstukken(haal):
        us_staten._splits(i)


def test_volgorde_is_numeriek(klein, monkeypatch):
    monkeypatch.setattr(mn, "hoofdstukken", lambda: {"MN:325F": "", "MN:2A": "", "MN:10": "", "MN:2": "", "MN:336": ""})
    assert mn.aan_te_vullen() == ["MN:2", "MN:2A", "MN:10", "MN:325F", "MN:336"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(mn, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 4 hoofdstukken"):
        mn.hoofdstukken(haal)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-MN" in dekking.REGISTERS and "US-MN" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("US-MN")
    assert lijst is mn.aan_te_vullen


def test_opgeheven_hoofdstuk_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("Minnesota 5B: geen sections gevonden")

    monkeypatch.setattr(us_staten, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-MN")[1]("MN:5B") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(us_staten, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-MN")[1]("MN:5B")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(mn, "TITELS", {"MN:336": "Minn. Stat. ch. 336"})
    gezien = []
    monkeypatch.setattr(us_staten, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-MN")[1]("MN:336")
    assert gezien == [("MN:336", "Minn. Stat. ch. 336")]
