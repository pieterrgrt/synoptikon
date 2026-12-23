"""NI: importer voor de Asamblea Nacional met verzonnen HTML (geen netwerk), register, bron en citeerwijze (#316)."""
from synoptikon.db import session
from synoptikon.importers import asamblea_ni, bronnen_wereld, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

HTML = "".join(f"<div>{r}</div>" for r in [
    "LIBRO I", "De las Personas21", "21 LIBRO I. Voetnoot.", "Artículo 1 Eerste lid.", "Tweede lid32.",
    "Artículo 2 Ámbito de la ley", "Tekst.", "Artículo 3 hasta el artículo 8 (inclusive).", "Artículo 9 Negen.",
    "Artículos 10 al 12 (inclusive)", "Artículo 13 Dertien.", "Dado en la ciudad de Managua", "Firmas"])


def test_artikelen_voetnoten_reeksen_en_slot():
    g = asamblea_ni.parse(HTML.encode(), "ni-consumidor")
    assert [(a.nummer, a.opschrift, a.tekst) for a in g.artikelen] == [
        ("1", None, "Eerste lid.\n\nTweede lid."), ("2", "Ámbito de la ley", "Tekst."), ("9", None, "Negen."),
        ("13", None, "Dertien.")]
    assert g.artikelen[0].pad == "LIBRO I De las Personas"


def test_burgerlijk_wetboek_voetnoten_en_tussenkoppen():
    kop = '<div align="center"><b>Cap&iacute;tulo III</b><br>\n<b><font face="Arial">Del dep&oacute;sito</font></b></div>'
    g = asamblea_ni.parse((
        '<b>Art&iacute;culo 1</b> Zie art&iacute;culo 510<sup><font face="Arial">87</font></sup>.<br>'
        '<font size="1">87 Art&iacute;culo 1. Voetnoot.</font><div align="center"><br><b>De la pesca</b></div>'
        'Art&iacute;culo 2 Zonder punt<font size="1" color="#212100"> 402</font><br><sup>402</sup> Art&iacute;culo 2. Voetnoot.<br>'
        f'Art&iacute;culo 3 Zie 3441.{kop}Art&iacute;culo 4 Vier.<br>Lid.<br>Del arrendamiento por mitad<br>Art&iacute;culo 5 Vijf.').encode(), "ni-civil")
    assert [(a.nummer, a.opschrift, a.tekst, a.pad) for a in g.artikelen] == [
        ("1", None, "Zie artículo 510.", None), ("2", None, "Zonder punt", None), ("3", None, "Zie 3441.", None),
        ("4", None, "Vier.\n\nLid.", "Capítulo III Del depósito"),
        ("5", None, "Vijf.", "Capítulo III Del depósito")]


def test_register_bron_en_citeerwijze():
    assert [w.wet for w in register.WETTEN if w.stelsel == "NI"] == [None, "Cn", "CPCN", "LPDCU"]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["NI"]) == "importer"
    bron = gegevensbronnen.van(asamblea_ni._pagina(asamblea_ni.BRONNEN["ni-civil"][0]))
    assert bron is not None and bron.stelsel == "NI" and bron.hergebruik == "onbekend"
    assert ("NI", "2509", "CPCN") in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 2509 CPCN")]
    with session() as s:
        assert s.get(Stelsel, "NI") is not None
