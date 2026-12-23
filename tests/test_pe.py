"""PE: opschonen van de MINJUS-uitgaven met verzonnen regels (geen netwerk), register, bron en citeerwijze (#316)."""
from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, pdfwet, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def test_opschrift_boven_het_artikel_voetnoten_en_concordanties():
    paginas = [["Código Civil  Decreto LegisLativo  Nº 295", "61", "TÍTULO I", "Principio de la Persona",
                "Sujeto de Derecho", "Artículo 1º.- Eerste zin.33", "  CONCORDANCIAS: R.M. 1", "    R.M. 2",
                "Capacidad de goce", "Artículo 2.- Tweede zin.", "33 Párrafo agregado.", "vervolg van de noot"]]
    a = pdfwet.artikelen(pdfwet._regels(pdfwet._pe_opschonen(paginas)))
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [
        ("1", "Sujeto de Derecho", "Eerste zin."), ("2", "Capacidad de goce", "Tweede zin.")]


def test_geschrapte_reeks_houdt_de_telling_bij():
    paginas = [["Artículo 1.- Een.", "Artículos 2º al 14º.- DEROGADOS213", "Artículo 15.- Vijftien."]]
    a = pdfwet.artikelen(pdfwet._regels(pdfwet._pe_opschonen(paginas)))
    assert [x.nummer for x in a] == [str(n) for n in range(1, 16)] and a[1].tekst == "DEROGADO"


def test_register_bron_en_citeerwijze():
    assert [w.id for w in register.WETTEN if w.stelsel == "PE"] == ["pe-civil", "pe-constitucion"]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["PE"]) == "importer"
    for i in ("pe-civil", "pe-constitucion"):
        bron = gegevensbronnen.van(pdfwet.BRONNEN[i][0])
        assert bron is not None and bron.stelsel == "PE" and bron.hergebruik == "onbekend"
    assert ("PE", "2", "Const") in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 2 Const")]
    with session() as s:
        assert s.get(Stelsel, "PE") is not None
