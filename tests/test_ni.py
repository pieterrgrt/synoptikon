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
    g = asamblea_ni.parse(HTML.encode(), "ni-civil")
    assert [(a.nummer, a.opschrift, a.tekst) for a in g.artikelen] == [
        ("1", None, "Eerste lid.\n\nTweede lid."), ("2", "Ámbito de la ley", "Tekst."), ("9", None, "Negen."),
        ("13", None, "Dertien.")]
    assert g.artikelen[0].pad == "LIBRO I De las Personas"


def test_register_bron_en_citeerwijze():
    assert [w.wet for w in register.WETTEN if w.stelsel == "NI"] == [None, "Cn", "CPCN", "LPDCU"]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["NI"]) == "importer"
    bron = gegevensbronnen.van(asamblea_ni._pagina(asamblea_ni.BRONNEN["ni-civil"][0]))
    assert bron is not None and bron.stelsel == "NI" and bron.hergebruik == "onbekend"
    assert ("NI", "2509", "CPCN") in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 2509 CPCN")]
    with session() as s:
        assert s.get(Stelsel, "NI") is not None
