"""US-PA: lijst van alle titles, dekking en nachtronde (#537), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, palegis, pennsylvania_register as pa
from synoptikon.services import dekking
from synoptikon.services.artikelen import herken


def _rij(nr, naam):
    ttl = f"{nr:02d}"
    return (f'<div name="title_{nr}">\n\tTitle {nr}:\n\t<a href="/statutes/consolidated/view-statute?txtType=HTM&amp;ttl={ttl}">\n\t{naam}\n\t</a></div>'
            f'<a href="/statutes/consolidated/view-statute?txtType=PDF&amp;ttl={ttl}">PDF</a>')


TOC = ('<a href="/statutes/consolidated/view-statute?txtType=HTM&amp;ttl=0">Constitution</a>'
       + _rij(18, "CRIMES AND OFFENSES") + _rij(6, "BAILEES AND FACTORS") + _rij(49, "MECHANICS&#39; LIENS"))


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(pa, "MINSTENS", 1)
    monkeypatch.setattr(pa, "TITELS", {})


def test_titles_zonder_de_grondwet(klein):
    uit = pa.titles(lambda url: TOC)
    assert uit == {"18": "Pennsylvania Consolidated Statutes, Title 18: CRIMES AND OFFENSES",
                   "6": "Pennsylvania Consolidated Statutes, Title 6: BAILEES AND FACTORS",
                   "49": "Pennsylvania Consolidated Statutes, Title 49: MECHANICS' LIENS"}
    assert pa.TITELS == uit


def test_volgorde_is_numeriek(monkeypatch):
    monkeypatch.setattr(pa, "titles", lambda: {"18": "", "6": "", "49": ""})
    assert pa.aan_te_vullen() == ["6", "18", "49"]


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(pa, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 3 titles"):
        pa.titles(lambda url: TOC)


def test_aansluiting_op_dekking_en_nachtronde():
    assert "US-PA" in dekking.REGISTERS and "US-PA" in bijwerken.AANVULLEN_STELSELS
    assert bijwerken._aanvullen_bron("US-PA")[0] is pa.aan_te_vullen


def test_title_die_alleen_in_naam_bestaat_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None):
        raise RuntimeError("Pennsylvania Consolidated Statutes titel 6: geen sections gevonden")

    monkeypatch.setattr(palegis, "haal_op", geen)
    assert bijwerken._aanvullen_bron("US-PA")[1]("6") is None

    def stuk(i, titel=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(palegis, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("US-PA")[1]("6")


def test_haal_geeft_titel_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(pa, "TITELS", {"18": "Crimes"})
    gezien = []
    monkeypatch.setattr(palegis, "haal_op", lambda i, titel=None: gezien.append((i, titel)) or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("US-PA")[1]("18")
    assert gezien == [("18", "Crimes")]


def test_section_met_decimaal_is_een_eigen_artikel():
    """§ 2709.1 werd als § 2709 gelezen; van een dubbel nummer bewaart de opslag alleen de eerste."""
    def sectie(kop, tekst):
        return f'<div class="Comment">18c2700s</div><p><b>§ {kop}</b></p><p>{tekst}</p>'

    bron = sectie("2709.&nbsp;&nbsp;Harassment.", "Een.") + sectie("2709.1.&nbsp;&nbsp;Stalking.", "Twee.") + sectie("2A103.  Definitions.", "Drie.")
    g = palegis.parse(bron.encode(), "18")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("2709", "Harassment"), ("2709.1", "Stalking"), ("2A103", "Definitions")]


def test_verwijzing_naar_een_section_met_decimaal():
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("§ 1725.1 PA Jud.")] == [("US-PA", "1725.1", "PA Jud.")]
