"""MX: lijst van alle federale wetten uit /leyes.php, hervorming, dekking en nachtronde (#570), zonder netwerk."""
import pytest

from synoptikon.importers import Geparseerd, bijwerken, ordenjuridico, ordenjuridico_register as mx
from synoptikon.services import dekking

RIJ = ("<tr><td width='20' align='center'>{n}</td><td width='250'><a href='#' class='basic' id='.././Documentos/Federal/{i}.doc'>"
       "{t}        </a></td><td width='90' align='center'>01-01-1928</td><td width='90' align='center'>{h}</td></tr>")
LIJST = ("Existen un Total de 3 Ordenamientos<br><table id='myTable'><tbody>"
         + RIJ.format(n=1, i="wo17186", t="C&oacute;digo Civil\n   Federal", h="17-01-2024")
         + RIJ.format(n=2, i="wo41", t="Ley General de Sociedades Mercantiles", h="Sin Reforma")
         + RIJ.format(n=3, i="wo5", t="Ley A", h="02-02-2020")
         + "</tbody></table><table id='myTabla'><tbody>"
         + RIJ.format(n=1, i="wo102496", t="Reglamento de la Ley Aduanera", h="28-12-2023") + "</tbody></table>")


@pytest.fixture
def klein(monkeypatch):
    monkeypatch.setattr(mx, "MINSTENS", 1)
    monkeypatch.setattr(mx, "TITELS", {})
    monkeypatch.setattr(mx, "HERVORMING", {})


def test_wetten_uit_de_eerste_tabel(klein):
    uit = mx.wetten(lambda: LIJST)
    assert uit == {"wo17186": "Código Civil Federal", "wo41": "Ley General de Sociedades Mercantiles", "wo5": "Ley A"}  # geen reglamento
    assert mx.HERVORMING["wo17186"] == "17-01-2024" and mx.TITELS == uit


def test_te_korte_lijst_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(mx, "MINSTENS", 10)
    with pytest.raises(RuntimeError, match="maar 3 federale wetten"):
        mx.wetten(lambda: LIJST)


def test_volgorde_is_numeriek(klein, monkeypatch):
    monkeypatch.setattr(mx, "wetten", lambda: {"wo17186": "", "wo41": "", "wo5": ""})
    assert mx.aan_te_vullen() == ["wo5", "wo41", "wo17186"]


def test_hervormde_wet_wordt_opnieuw_opgehaald(klein):
    mx.wetten(lambda: LIJST)
    assert mx.hervormd({"wo17186": "texto vigente; lijst: hervorming 17-01-2023", "wo5": "texto vigente; lijst: hervorming 02-02-2020",
                        "onbekend": "x"}) == {"wo17186"}


def test_hervorming_komt_in_de_versie():
    html = "<p>Artículo 1.- Een.</p>".encode("cp1252")
    assert ordenjuridico.parse(html, "wo1", hervorming="17-01-2024").versie.endswith("; lijst: hervorming 17-01-2024")
    assert "lijst:" not in ordenjuridico.parse(html, "wo1").versie


def test_aansluiting_op_dekking_en_nachtronde():
    assert "MX" in dekking.REGISTERS and "MX" in bijwerken.AANVULLEN_STELSELS
    lijst, _ = bijwerken._aanvullen_bron("MX")
    assert lijst is mx.aan_te_vullen


def test_wet_zonder_artikelen_is_zonder_tekst(monkeypatch):
    def geen(i, titel=None, hervorming=None):
        raise RuntimeError("Orden Jurídico wo9: geen artikelen gevonden")

    monkeypatch.setattr(ordenjuridico, "haal_op", geen)
    assert bijwerken._aanvullen_bron("MX")[1]("wo9") is None

    def stuk(i, titel=None, hervorming=None):
        raise RuntimeError("iets anders")

    monkeypatch.setattr(ordenjuridico, "haal_op", stuk)
    with pytest.raises(RuntimeError, match="iets anders"):
        bijwerken._aanvullen_bron("MX")[1]("wo9")


def test_haal_geeft_titel_en_hervorming_uit_de_lijst(monkeypatch):
    monkeypatch.setattr(mx, "TITELS", {"wo5": "Ley A"})
    monkeypatch.setattr(mx, "HERVORMING", {"wo5": "02-02-2020"})
    gezien = []
    monkeypatch.setattr(ordenjuridico, "haal_op", lambda i, titel=None, hervorming=None: gezien.append((i, titel, hervorming))
                        or Geparseerd(wet_id=i, titel=titel or "", versie="v", bron_url="u", artikelen=[]))
    bijwerken._aanvullen_bron("MX")[1]("wo5")
    assert gezien == [("wo5", "Ley A", "02-02-2020")]
