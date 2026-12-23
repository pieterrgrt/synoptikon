"""EC en GQ: registerregels, citeerregels en de vormen van de Ecuadoraanse grondwet-pdf (#315)."""
from synoptikon.importers import bronnen_wereld, pdfwet, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def test_voetnootcijfer_voor_de_kop_en_kopjes_in_gewone_letters():
    regels = ["ÍNDICE", "TÍTULO IX\t 191", "Título I", "Elementos del Estado", "CAPÍTULO PRIMERO", "Principios",
              "Art. 1.- Uno.", "125 1", "4Art. 2.- Dos.", "Numeral sustituido por la enmienda.", "Voetnoot."]
    a = pdfwet.artikelen(pdfwet._regels([regels, ["Art. 3.- Tres.", "DISPOSICIÓN FINAL", "Slot."]]))
    assert [(x.nummer, x.tekst) for x in a] == [("1", "Uno."), ("2", "Dos."), ("3", "Tres.")]
    assert a[0].pad == "Título I Elementos del Estado › CAPÍTULO PRIMERO Principios"


def test_koppen_na_tab_alt_en_rangtelwoorden():
    regels = ["CAPÍTULO PRIMERO", "Art. 1.- Uno.\t SECCIÓN SEXTA", "Justicia", "Art. 2.- Ver el", "Capítulo IV Título II de este Código.",
              "SECCIÓN DUODÉCIMA", "Transporte", "Alt. 3.- Tres.", "5 Último inciso suprimido por la enmienda.", "Voetnoot."]
    a = pdfwet.artikelen(pdfwet._regels([regels]))
    assert [x.nummer for x in a] == ["1", "2", "3"]
    assert a[1].pad.endswith("SECCIÓN SEXTA Justicia") and a[1].tekst == "Ver el Capítulo IV Título II de este Código."
    assert a[2].pad.endswith("SECCIÓN DUODÉCIMA Transporte") and a[2].tekst == "Tres."


def test_ley_fundamental_genummerde_leden():
    regels = ["TÍTULO PRIMERO", "PRINCIPIOS FUNDAMENTALES", "Artículo 1.-", "1. Guinea Ecuatorial es un Estado soberano.",
              "2.- Se reconoce.", "Documento firmado", "Artículo 2.-", "La soberanía pertenece al pueblo."]
    a = pdfwet.artikelen(pdfwet._regels([regels]))
    assert [x.nummer for x in a] == ["1", "2"] and a[0].tekst == "1. Guinea Ecuatorial es un Estado soberano.\n\n2.- Se reconoce."
    assert a[0].pad == "TÍTULO PRIMERO PRINCIPIOS FUNDAMENTALES"


def test_register_bron_en_inventaris():
    for stelsel, wet in (("EC", "CRE"), ("GQ", "LFGE")):
        w = [w for w in register.WETTEN if w.stelsel == stelsel]
        assert [(x.wet, x.importer) for x in w] == [(wet, "pdfwet")] and w[0].id in pdfwet.BRONNEN
        assert any(b.stelsel == stelsel for b in gegevensbronnen.BRONNEN)
        assert bronnen_wereld.status(bronnen_wereld.per_code()[stelsel]) == "importer"


def test_citeerregels():
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 66 CRE")} == {("EC", "66", "CRE")}
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 13 LFGE")} == {("GQ", "13", "LFGE")}
