"""MX: importer voor Orden Jurídico met verzonnen HTML (geen netwerk), register, bron en citeerwijze (#316)."""
import pytest

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, ordenjuridico, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken, sleutel

HTML = "".join(f"<p class=x>{r}</p>" for r in [
    "CÓDIGO", "TEXTO VIGENTE", "Última reforma publicada DOF", "17 de enero de 2024", "LIBRO PRIMERO", "De las Personas",
    "Título Primero", "De las <i>cosas</i>", "Artículo 1o.- Eerste.", "Artículo reformado DOF 23-12-1974", "Tweede lid.",
    "Cantidad actualizada DOF 21-12-2023", "Nota: redactie.", "Definición adicionada DOF 04-06-2014", "PARTE SEGUNDA",
    "ARTICULO 2°.- Twee (sic DOF 01-01-2000).", "Artículo 2 Bis.- Bis.", "Artículo 2 Bis 1. Bis een.", "Artículo 2448 A.- te ver: aanhaling.",
    "Artículo 3.- Drie.", "TRANSITORIOS", "Artículo 1.- Overgang."])


def test_artikelen_notities_indeling_en_slot():
    g = ordenjuridico.parse(HTML.encode("cp1252"), "wo1")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [
        ("1", "Eerste.\n\nTweede lid."), ("2", "Twee."), ("2 bis", "Bis."),
        ("2 bis 1", "Bis een.\n\nArtículo 2448 A.- te ver: aanhaling."), ("3", "Drie.")]
    assert g.artikelen[0].pad == "LIBRO PRIMERO De las Personas › Título Primero De las cosas"
    assert g.versie == "texto vigente, última reforma DOF 17 de enero de 2024"
    with pytest.raises(ValueError):
        ordenjuridico.haal_op("../x")


def test_redactiekader_en_tussenkop_in_gewone_letters():
    g = ordenjuridico.parse((
        "<p>Artículo 1.- Een.</p><table><tr><td><p><b>Nota:</b> El Artículo 14.</p><p>Artículo 54.- Las enajenaciones.</p>"
        "</td></tr></table><p align=center style='x'><b>De la Capacidad</b></p><p>Artículo 2.- Twee.</p>"
        "<p>Párrafo adicionado DOF, 30-10-2024</p><table><tr><td><p>Tarifa</p></td></tr></table>").encode("cp1252"), "wo1")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("1", "Een."), ("2", "Twee.\n\nTarifa")]


def test_register_bron_en_citeerwijze():
    assert [w.wet for w in register.WETTEN if w.stelsel == "MX"] == [None, "CPEUM", "CCom", "LGSM", "LFPC", "CNPCF"]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["MX"]) == "importer"
    bron = gegevensbronnen.van("https://www.ordenjuridico.gob.mx/Documentos/Federal/html/wo41.html")
    assert bron is not None and bron.stelsel == "MX" and bron.hergebruik == "onbekend"
    assert ("MX", "1390 bis 1", "CCom") in [(r.stelsel, r.nummer, r.wet) for r in herken("art. 1390 bis 1 CCom")]
    assert sleutel("MX", "2 bis") < sleutel("MX", "2 bis 1") < sleutel("MX", "3")
    with session() as s:
        assert s.get(Stelsel, "MX") is not None
