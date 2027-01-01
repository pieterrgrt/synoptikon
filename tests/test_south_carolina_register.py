"""US-SC: lijst van alle hoofdstukken uit de titlelijsten, dekking en nachtronde (#536), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, south_carolina_register as sc, us_staten
from synoptikon.services import dekking


def _rij(kop, pad):
    return f'<tr>\n<td>{kop}</td>\n<td><a href="/code/{pad}.php">HTML</a></td>\n<td><a href="/getfile.php?TYPE=CODEOFLAWS">Word</a></td>\n</tr>'


TOC = ('<a href="/code/title1.php">Title 1</a><a href="/code/title36.php">Title 36</a><a href="/code/title36.php">dubbel</a>'
       '<a href="/code/title62.php">Title 62</a><a href="/coderegs/statmast.php">Regulations</a>')
TITLES = {
    sc.BASIS + "/code/title1": _rij("CHAPTER 18 - REVIEW OF  REGISTRATION &amp; LICENSING", "t01c018"),
    sc.BASIS + "/code/title36": _rij("CHAPTER 2 - COMMERCIAL CODE—SALES", "t36c002") + _rij("CHAPTER 2A - COMMERCIAL CODE—LEASES", "t36c002A")
        + _rij("CHAPTER 6 - BULK TRANSFERS [REPEALED]", "t36c006") + _rij("CHAPTER 10 - EFFECTIVE DATE AND REPEALER", "t36c010")
        + _rij("CHAPTER 21R - RESERVED", "t36c021R"),
    sc.BASIS + "/code/title62": _rij("ARTICLE 5 - PROTECTION OF PERSONS", "t62c005"),
}


def haal(url):
    return TOC if url == sc.TOC else TITLES[url]


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(sc, "MINSTENS", 1)
    monkeypatch.setattr(sc, "TITELS", {})


def test_hoofdstukken_zonder_de_opgeheven(klein):
    uit = sc.hoofdstukken(haal)
    assert sorted(uit) == ["SC:1.18", "SC:36.10", "SC:36.2", "SC:36.2A", "SC:62.5"]
    assert uit["SC:1.18"] == "S.C. Code title 1, ch. 18: REVIEW OF REGISTRATION & LICENSING"
    assert sc.TITELS == uit


def test_ids_passen_bij_us_staten(klein):
    for i in sc.hoofdstukken(haal):
        us_staten._splits(i)


def test_adres_van_een_hoofdstuk_met_letter():
    staat, deel = us_staten._splits("SC:36.2A")
    assert staat.urls(deel, 2027) == "https://www.scstatehouse.gov/code/t36c002A.php"


def test_sections_van_een_hoofdstuk_met_letter():
    bron = ('<div><span style="font-weight: bold;">SECTION 36-2A-101.</span> Short title.<br><br>This chapter may be cited as Leases.'
            '<br><br>HISTORY: 2001 Act No. 67.<br><br></div>')
    g = us_staten.parse(bron.encode(), "SC:36.2A")
    assert [(a.nummer, a.opschrift, a.tekst) for a in g.artikelen] == [("36-2A-101", "Short title", "This chapter may be cited as Leases.")]


def test_sections_met_een_kop_die_niet_vet_is():
    """Zo staan heel Title 36 ch. 2A en 4A in de bron, en elders losse sections (bijv. 16-3-659.1)."""
    bron = ('<div><span style="font-weight: bold;">SECTION 16-3-659.</span> Eerste.<br><br>Tekst een, zie Section 16-3-1.<br><br>HISTORY: 1977.<br><br>'
            'SECTION 16-3-659.1. Evidence; admissibility.<br><br>Tekst twee.<br><br>SECTION 17-1-10. van een andere wet, aangehaald.<br><br>HISTORY: 1978.<br><br>'
            'SECTIONS 16-3-670 to 16-3-690. Reserved.<br><br></div>')
    g = us_staten.parse(bron.encode(), "SC:16.3")
    assert [(a.nummer, a.opschrift, a.tekst) for a in g.artikelen] == [
        ("16-3-659", "Eerste", "Tekst een, zie Section 16-3-1."),
        ("16-3-659.1", "Evidence; admissibility", "Tekst twee.\n\nSECTION 17-1-10. van een andere wet, aangehaald."),
    ]


def test_volgorde_is_per_title_en_numeriek(klein, monkeypatch):
    monkeypatch.setattr(sc, "hoofdstukken", lambda: {"SC:36.10": "", "SC:36.2A": "", "SC:4.1": "", "SC:36.2": "", "SC:15.3": ""})
    assert sc.aan_te_vullen() == ["SC:4.1", "SC:15.3", "SC:36.2", "SC:36.2A", "SC:36.10"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(sc, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 5 hoofdstukken"):
        sc.hoofdstukken(haal)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-SC" in dekking.REGISTERS and "US-SC" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("US-SC")
    assert lijst is sc.aan_te_vullen


def test_leeg_hoofdstuk_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("South Carolina 4.3: geen sections gevonden")

    monkeypatch.setattr(us_staten, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-SC")[1]("SC:4.3") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(us_staten, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-SC")[1]("SC:4.3")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(sc, "TITELS", {"SC:36.2A": "Leases"})
    gezien = []
    monkeypatch.setattr(us_staten, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-SC")[1]("SC:36.2A")
    assert gezien == [("SC:36.2A", "Leases")]
