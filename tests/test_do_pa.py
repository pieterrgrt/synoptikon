"""DO en PA: grondwet in register, bron en inventaris (#316)."""
from synoptikon.importers import bronnen_wereld, pdfwet, register
from synoptikon.services import gegevensbronnen


def test_grondwetten_geregistreerd():
    for code in ("DO", "PA"):
        wet, = [w for w in register.WETTEN if w.stelsel == code]
        assert gegevensbronnen.van(pdfwet.BRONNEN[wet.id][0]).stelsel == code
        assert bronnen_wereld.status(bronnen_wereld.per_code()[code]) == "importer"
