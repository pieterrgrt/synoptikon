"""DO en PA: grondwet in register, bron en inventaris (#316)."""
from synoptikon.importers import bronnen_wereld, pdfwet, register
from synoptikon.services import gegevensbronnen


def test_grondwetten_geregistreerd():
    for code in ("DO", "PA"):
        wet, = [w for w in register.WETTEN if w.stelsel == code]
        assert gegevensbronnen.van(pdfwet.BRONNEN[wet.id][0]).stelsel == code
        assert bronnen_wereld.status(bronnen_wereld.per_code()[code]) == "importer"


def test_slotformule_hoort_niet_bij_art_328():
    from synoptikon.importers import pdfwet

    paginas = [["ARTÍCULO 328. Twee.", "“Dada en la ciudad de Panamá, a los 11 días", "Firmas"], ["Más firmas"]]
    assert pdfwet._pa_opschonen(paginas) == [["ARTÍCULO 328. Twee."]]
