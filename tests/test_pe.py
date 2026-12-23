"""PE: opschonen van de MINJUS-uitgaven met verzonnen regels (geen netwerk), register, bron en citeerwijze (#316)."""
from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, pdftekst, pdfwet, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def _artikelen(regels):
    paginas = [[pdftekst.VET + r[1:] if r.startswith("*") else r for r in regels]]
    return pdfwet.artikelen(pdfwet._regels(pdfwet._pe_opschonen(paginas)))


def test_opschrift_verwijzing_en_concordantie():
    a = _artikelen(["61", "*TÍTULO I", "*Principio de la Persona", "*Sujeto de Derecho", "*Artículo 1º.- Salvo lo del",
                    "Artículo 6º.", "  CONCORDANCIA: R.M. 1", "R.M. 2", "*Capacidad de goce", "*Artículo 2.- Zie 96º.64"])
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [
        ("1", "Sujeto de Derecho", "Salvo lo del Artículo 6º."), ("2", "Capacidad de goce", "Zie 96º.")]


def test_punt_voor_het_gradenteken():
    a = _artikelen(["*Artículo 1.- Een.", "*Plazo del tutor", "*Artículo 2.º- Twee."])
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [("1", None, "Een."), ("2", "Plazo del tutor", "Twee.")]


def test_geschrapte_reeksen_houden_de_telling_bij():
    a = _artikelen(["*Artículo 1.- Een.", "Artículos 2º al 14º.- DEROGADOS213", "Artículos 15º y 16º.- DEROGADOS",
                    "*Artículo 17.- Zeventien."])
    assert [x.nummer for x in a] == [str(n) for n in range(1, 18)] and a[1].tekst == "DEROGADO"


def test_register_bron_en_citeerwijze():
    assert [w.id for w in register.WETTEN if w.stelsel == "PE"] == ["pe-civil", "pe-constitucion"]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["PE"]) == "importer"
    for i in ("pe-civil", "pe-constitucion"):
        bron = gegevensbronnen.van(pdfwet.BRONNEN[i][0])
        assert bron is not None and bron.stelsel == "PE" and bron.hergebruik == "onbekend"
    assert ("PE", "2", "Const") in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 2 Const")]
    with session() as s:
        assert s.get(Stelsel, "PE") is not None
