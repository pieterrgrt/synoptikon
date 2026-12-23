"""HN en TL: pdf-importer (kleine fixtures, geen netwerk), registerregels en citeerregels (#315)."""
from pathlib import Path

import pytest

from synoptikon.importers import bronnen_wereld, pdfwet, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def _lees(naam: str) -> list[pdfwet.Artikel]:
    return pdfwet.artikelen(pdfwet._regels([(FIX / naam).read_text().split("\n")]))


def test_honduras_voetteken_aan_het_nummer():
    regels = """CAPITULO I
DE LA ORGANIZACIÓN DEL ESTADO
ARTICULO 1. Honduras es un Estado de derecho,
según el artículo 9 de esta Constitución.
ARTICULO 2.1 La soberanía corresponde al pueblo.
ARTICULO 31 El pueblo tiene derecho.
1 El Artículo 2 fue reformado.
ARTICULO 99. Voetnoottekst die wegvalt.""".split("\n")
    a = pdfwet.artikelen(pdfwet._regels([regels]))
    assert [x.nummer for x in a] == ["1", "2", "3"]  # "31" is artikel 3 met voetnootcijfer 1
    assert a[0].tekst == "Honduras es un Estado de derecho, según el artículo 9 de esta Constitución."
    assert a[1].tekst == "La soberanía corresponde al pueblo."
    assert a[0].pad == "CAPITULO I DE LA ORGANIZACIÓN DEL ESTADO"


def test_opschrift_in_hoofdletters():
    a = pdfwet.artikelen(["Artículo 1.- DERECHO DE ACCESO.", "Toda persona.", "Artículo 2. DEFINICIONES. Para todos los efectos."])
    assert [(x.opschrift, x.tekst) for x in a] == [("DERECHO DE ACCESO", "Toda persona."),
                                                   ("DEFINICIONES", "Para todos los efectos.")]


def test_timor_inhoudsopgave_wint_niet_van_het_wetboek():
    a = _lees("pdfwet_tl_kort.txt")
    assert a[0].nummer == "1" and a[0].opschrift == "Fontes imediatas"
    assert a[0].tekst.startswith("1. As leis são fontes imediatas do direito.")
    assert [x.nummer for x in a] == [str(n) for n in range(1, len(a) + 1)]


def test_lettersuffix_en_punt_na_het_woord():
    a = pdfwet.artikelen(["Artículo 1. Een.", "Artículo 1-A12. Twee.", "Artículo 1 B21.- Drie.", "Artículo. 2. Vier."])
    assert [(x.nummer, x.tekst) for x in a] == [("1", "Een."), ("1-A", "Twee."), ("1-B", "Drie."), ("2", "Vier.")]


def test_voetnootblok_valt_weg():
    regels = ["ARTICULO 1. Tekst die doorloopt", "2 Interpretado. Decreto 412-2002.", "Voetnoottekst."]
    a = pdfwet.artikelen(pdfwet._regels([regels, ["op de volgende pagina."]]))
    assert a[0].tekst == "Tekst die doorloopt op de volgende pagina."


def test_streeplijn_midden_in_een_tabel_gooit_niets_weg():
    regels = ["Artículo 1. Tabel:", "________________", "187 Ceguera de un ojo.", "____________ 63Reformado. Decreto 245/1998.",
              "Voetnoot."]
    a = pdfwet.artikelen(pdfwet._regels([regels]))
    assert "187 Ceguera" in a[0].tekst and "Voetnoot" not in a[0].tekst and "___" not in a[0].tekst


def test_paden_in_een_portugees_wetboek():
    a = pdfwet.artikelen(["LIVRO I", "PARTE GERAL", "TÍTULO I", "Das leis", "CAPÍTULO I", "Fontes", "Artigo 1º", "Um.",
                          "SUBSECÇÃO II", "Negócios", "Artigo 2º", "Dois.", "LIVRO II", "Direito das obrigações",
                          "Artigo 3º", "Três."])
    assert a[0].pad == "LIVRO I › PARTE GERAL › TÍTULO I Das leis › CAPÍTULO I Fontes"
    assert a[0].tekst == "Um." and a[1].pad.endswith("SUBSECÇÃO II Negócios")
    assert a[2].pad == "LIVRO II Direito das obrigações"


def test_citeerregel_met_letter():
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 120-A CFHN")} == {("HN", "120-A", "CFHN")}


@pytest.mark.parametrize("stelsel,afkortingen", [("HN", ["CRHN", "CFHN", "CPCHN", "CTHN", "CTRHN"]),
                                                 ("TL", ["CRDTL", "CCTL"])])
def test_register_bron_en_inventaris(stelsel, afkortingen):
    w = [w for w in register.WETTEN if w.stelsel == stelsel]
    assert [x.wet for x in w] == afkortingen
    assert all(x.importer == "pdfwet" and x.id in pdfwet.BRONNEN for x in w)
    assert any(b.stelsel == stelsel for b in gegevensbronnen.BRONNEN)
    assert bronnen_wereld.status(bronnen_wereld.per_code()[stelsel]) == "importer"


def test_citeerregels():
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 65 CRHN")} == {("HN", "65", "CRHN")}
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 1100 CCTL")} == {("TL", "1100", "CCTL")}


def test_honduras_kopjes_en_voetnootcijfers():
    regels = ["ARTICULO 1. El contrato puede ser verbal o escrito.1", "Derogado 2", "PERÍODO DE PRUEBA",
              "ARTICULO 2. Se aplica el literal b) del artículo 499", "y rige por el término de 30"]
    g = pdfwet.artikelen(pdfwet._zonder_voetcijfers(regels), kopjes=True)
    assert g[0].tekst == "El contrato puede ser verbal o escrito. Derogado"
    assert g[1].pad == "PERÍODO DE PRUEBA"
    assert g[1].tekst.endswith("artículo 499 y rige por el término de 30")  # echte cijfers blijven
