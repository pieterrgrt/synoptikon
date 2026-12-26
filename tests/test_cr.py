"""CR: SINALEVI-importer (kleine fixture, geen netwerk), registerregels en citeerregels (#253)."""
import json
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
    assert [(x.wet, x.id) for x in w][:3] == [("CPCR", "871"), ("CCCR", "15437"), ("CComCR", "6239")]
    assert len(w) == 9 and {x.importer for x in w} == {"sinalevi"}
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


def test_sinalevi_redactionele_opmerkingen_horen_niet_bij_de_wettekst():
    """#429: "(NOTA: …)" en "(Texto modificado por resolución de la Sala …)", ook als het sluithaakje ontbreekt (70, 984)."""
    g = sinalevi.parse((FIX / "cr_opmerkingen.json").read_bytes(), "871")
    per = {a.nummer: a.tekst for a in g.artikelen}
    assert list(per) == ["75", "104", "140", "70", "468", "592", "984"]
    for tekst in per.values():
        for woord in ("nota:", "reformado", "modificado", "numeración", "su número fue", "sala constitucional"):
            assert woord not in tekst.lower()
    assert g.artikelen[0].pad.endswith("Capítulo Único")  # de opmerking onder de kop is geen deel van de kop
    assert "Tribunal Supremo de Elecciones;\n\n3) Expedir las cédulas de identidad;" in per["104"]
    assert "naturales del Estado. La aprobación legislativa a estos contratos" in per["140"]
    assert per["70"].endswith("cuando preceda la tutela.")
    assert "no se subsanare el defecto. La vigencia de las anotaciones contempladas en los incisos 1), 2), 3) y 4)" in per["468"]
    assert "de que murió.\n\n4) Del cónyuge adúltero" in per["592"] and per["592"].endswith("herederos legítimos del testador.")
    assert per["984"].endswith("cuando éste se hubiere efectuado a plazo.")
    assert sinalevi._ANNOTATIE.sub("", "El impuesto (por ley nacional) se paga. (Por Ley N° 1 se reformó)") == "El impuesto (por ley nacional) se paga. "


def _parse(tekst: str):
    h = "".join(f"<p>{r}</p>" for r in tekst.strip().split("\n"))
    return sinalevi.parse(json.dumps({"html": h}).encode(), "81360").artikelen


def test_aangehaalde_artikelen_van_een_andere_wet_tellen_niet():
    a = _parse("""ARTÍCULO 1.- Uno.
ARTÍCULO 2.- Se reforma el Código Civil:
ARTÍCULO 543.- Texto ajeno.
ARTÍCULO 3.- Tres.""")
    assert [x.nummer for x in a] == ["1", "2", "3"]


def test_verwisselde_artikelen_blijven_allebei_staan():
    a = _parse("\n".join(f"ARTÍCULO {n}.- Tekst {n}." for n in (1, 2, 3, 5, 4, 6)))
    assert [x.nummer for x in a] == ["1", "2", "3", "5", "4", "6"]


def test_kop_zonder_het_gewone_leesteken():
    a = _parse("""Artículo 1.- Uno, según el
Artículo 9 de la ley.
Ficha Artículo 1
Incumplimiento de deberes
Artículo 2 Sera reprimido con prisión.
Artículo.3-El dueño.
Artículo4.- Cuatro.""")
    assert [x.nummer for x in a] == ["1", "2", "3", "4"]
    assert a[0].tekst == "Uno, según el Artículo 9 de la ley." and a[1].tekst.startswith("Sera")


def test_afgebroken_verwijzing_met_hoofdletter_is_geen_kop():
    a = _parse("""Artículo 1.- Las penas del
Artículo 2 Constitucional se aplican, y ver el
Artículo 7
Cuando proceda, y el
Artículo 250 De la ley.
Ficha Artículo 1
Artículo 2.- Dos.""")
    assert [x.nummer for x in a] == ["1", "2"] and a[1].tekst == "Dos."
    assert a[0].tekst.endswith("Artículo 250 De la ley.")


def test_pad_met_boek_titel_en_hoofdstuk():
    a = _parse("""LIBRO PRIMERO
TÍTULO I
DISPOSICIONES GENERALES
CAPÍTULO I
Principios
ARTÍCULO 1.- Uno.
CAPÍTULO II
Normas
ARTÍCULO 2.- Dos.""")
    assert a[0].pad == "LIBRO PRIMERO › TÍTULO I DISPOSICIONES GENERALES › CAPÍTULO I Principios"
    assert a[1].pad == "LIBRO PRIMERO › TÍTULO I DISPOSICIONES GENERALES › CAPÍTULO II Normas"


def test_noten_van_sinalevi_en_het_hof_vallen_weg():
    a = _parse("""ARTÍCULO 1.- La norma rige. (Nota Sinalevi: véase la ley 3503)
ARTÍCULO 2.- (Derogado por el artículo 4° punto II) inciso a) de la ley que aprobó el Código Procesal)
ARTÍCULO 3.- Queda vigente.
(Interpretado por la Sala Constitucional en el sentido que:
"a) son inconstitucionales las convenciones")""")
    assert a[0].tekst == "La norma rige." and a[1].tekst.startswith("(Derogado por") and a[1].tekst.endswith("Procesal)")
    assert a[2].tekst == "Queda vigente."
