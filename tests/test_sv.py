"""SV: grondwet uit de pdf van de Asamblea (geen netwerk): slot eraf, register, bron en tussencertificaat (#316)."""
import ssl

from synoptikon.importers import bronnen_wereld, pdfwet, register
from synoptikon.services import gegevensbronnen


def test_ondertekening_en_decretenlijst_horen_niet_bij_het_slotartikel():
    paginas = [["Art. 1.- El Salvador reconoce.", "Art. 2.- Toda persona.", "DADO EN EL SALON DE SESIONES", "(1) D. L. N 1"],
               ["(2) D. L. N 2"]]
    assert pdfwet._sv_opschonen(paginas) == [["Art. 1.- El Salvador reconoce.", "Art. 2.- Toda persona."]]


def test_register_bron_en_certificaat():
    assert [w.id for w in register.WETTEN if w.stelsel == "SV"] == ["sv-constitucion"]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["SV"]) == "importer"
    url = pdfwet.BRONNEN["sv-constitucion"][0]
    assert gegevensbronnen.van(url).stelsel == "SV"
    context = pdfwet._transport(url)["transport"]._pool._ssl_context
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert pdfwet._transport("https://example.org/x.pdf") == {}
