"""US-WV: lijst van alle articles uit de sitemap, dekking en nachtronde (#565), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, us_staten, westvirginia_register as wv
from synoptikon.services import dekking

LOC = "<url><loc>https://code.wvlegislature.gov/{}/</loc><lastmod>2026-10-13</lastmod></url>\n"
SITEMAP = "".join(LOC.format(p) for p in [
    "", "46", "46-1", "46-2", "46-10", "46A", "46A-6", "5A", "5A-1", "31D", "31D-1", "46-2-201", "11-2-5A(2)"])


def haal(url):
    assert url == wv.SITEMAP
    return SITEMAP


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(wv, "MINSTENS", 1)
    monkeypatch.setattr(wv, "TITELS", {})


def test_articles_uit_de_sitemap(klein):
    uit = wv.articles(haal)
    assert sorted(uit) == ["WV:31D-1", "WV:46-1", "WV:46-10", "WV:46-2", "WV:46A-6", "WV:5A-1"]  # geen hoofdstukken of sections
    assert uit["WV:46A-6"] == "West Virginia Code chapter 46A, article 6"
    assert wv.TITELS == uit


def test_ids_passen_bij_us_staten(klein):
    for i in wv.articles(haal):
        us_staten._splits(i)


def test_volgorde_is_numeriek(monkeypatch):
    monkeypatch.setattr(wv, "articles", lambda: {"WV:46-10": "", "WV:46-2": "", "WV:46A-6": "", "WV:5A-1": "", "WV:5-3": ""})
    assert wv.aan_te_vullen() == ["WV:5-3", "WV:5A-1", "WV:46-2", "WV:46-10", "WV:46A-6"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(wv, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 6 articles"):
        wv.articles(haal)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-WV" in dekking.REGISTERS and "US-WV" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("US-WV")
    assert lijst is wv.aan_te_vullen


def test_leeg_article_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("West Virginia 46-2: geen sections gevonden")

    monkeypatch.setattr(us_staten, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-WV")[1]("WV:46-2") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(us_staten, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-WV")[1]("WV:46-2")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(wv, "TITELS", {"WV:46-2": "West Virginia Code chapter 46, article 2"})
    gezien = []
    monkeypatch.setattr(us_staten, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-WV")[1]("WV:46-2")
    assert gezien == [("WV:46-2", "West Virginia Code chapter 46, article 2")]
