"""CR: SINALEVI-importer (kleine fixture, geen netwerk), registerregels en citeerregels (#253)."""
from pathlib import Path

from synoptikon.importers import bronnen_wereld, register, sinalevi
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_sinalevi_artikelen_koppen_en_annotaties():
    g = sinalevi.parse((FIX / "cr_sinalevi_kort.json").read_bytes(), "15437")
    assert (g.titel, g.ruw_extensie) == ("Código Civil", "json")
    assert "versie 22 van 22" in g.versie
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "4", "5 bis"]  # overgangsbepaling valt weg
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].tekst == "Las fuentes escritas del ordenamiento jurídico privado costarricense son la Constitución, los tratados internacionales y la ley."
    assert "reformado" not in per["1"].tekst  # annotatie valt weg
    assert per["1"].pad == "TÍTULO PRELIMINAR › CAPÍTULO I Fuentes del Derecho"
    assert per["3"].pad == "TÍTULO PRELIMINAR › CAPÍTULO II Efectos de la ley"
    assert per["4"].pad == per["3"].pad  # artikel zonder Ficha-regel ervoor
    assert per["5 bis"].pad == "TÍTULO I De las personas"


def test_register_en_bron():
    w = [w for w in register.WETTEN if w.stelsel == "CR"]
    assert [(x.wet, x.importer, x.id) for x in w] == [("CPCR", "sinalevi", "871"), ("CCCR", "sinalevi", "15437")]
    assert any(b.domein == "www.sinalevi.go.cr" for b in gegevensbronnen.BRONNEN)


def test_citeerregel_costa_rica():
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 45 CPCR")} == {("CR", "45", "CPCR")}
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 1045 CCCR")} == {("CR", "1045", "CCCR")}


def test_inventaris_cr_importer():
    inv = bronnen_wereld.per_code()
    assert bronnen_wereld.status(inv["CR"]) == "importer"
    assert "22-12-2026" in inv["CR"].reden


def test_sinalevi_hard_afgebroken_regels_zijn_geen_kop():
    g = sinalevi.parse((FIX / "cr_afgebroken.json").read_bytes(), "15437")
    per = {a.nummer: a.tekst for a in g.artikelen}
    assert list(per) == ["7", "14", "81", "453", "890", "1111", "48"]
    assert per["7"].endswith("hubieren aplicado de esa manera.")
    assert per["14"] == "Las disposiciones de este Código se aplicarán como supletorias de las materias regidas por otras leyes."
    assert per["81"] == "DEROGADO"
    assert per["453"].endswith("La naturaleza del título que deba inscribirse y su fecha.")
    assert per["890"].startswith("(Derogado por el artículo 73") and per["890"].endswith("17 de febrero de 1969)")
    assert "falta o imprudencia grave de su parte." in per["1111"] and per["1111"].endswith("relación crediticia.")
    assert per["48"].endswith("Sala indicada en el artículo 10.")


def test_sinalevi_overgangsbepalingen_noten_en_vervallen_opsomming():
    g = sinalevi.parse((FIX / "cr_noten.json").read_bytes(), "871")
    per = {a.nummer: a.tekst for a in g.artikelen}
    assert list(per) == ["85", "96", "893", "135", "42"]
    assert per["135"].endswith("el Presidente de la Asamblea Legislativa.")
    assert per["42"].endswith("salvo cuando proceda el recurso de revisión.")
    assert "Transitorio" not in per["85"]
    assert "Para que el" not in per["96"] and per["96"].endswith("de la Asamblea Legislativa.")
    assert per["893"].endswith("(Derogado por el artículo 73 inciso 73.1 de la Ley Concursal de Costa Rica, N° 9957 del 14 de abril de 2021)")
