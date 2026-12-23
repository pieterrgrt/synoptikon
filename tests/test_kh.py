"""KH: pdf-vorm "Article N:" met Engelse hoofdstukken, register, bron en inventaris; NP, YE en BN zonder bron (#315)."""
from synoptikon.importers import bronnen_wereld, pdfwet, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def test_hoofdstuk_en_opschrift():
    regels = ["CHAPTER I : WIDGETS", "Article 1:   Scope", "", "This law applies.", "CHAPTER II: MORE", "Article 2:",
              "Widgets are round."]
    a = pdfwet._kop_als_eerste_alinea(pdfwet.artikelen(regels))
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [("1", "Scope", "This law applies."), ("2", None, "Widgets are round.")]
    assert a[0].pad.startswith("CHAPTER I") and a[1].pad.startswith("CHAPTER II")


def test_vormen_uit_de_bronnen():
    d38 = pdfwet._kh_contract_opschonen([["Article 113:", "One.", "Article : 114:", "Two.", "Article l 115:", "Three."]])
    assert [x.nummer for x in pdfwet.artikelen(["Article 112:", "Zero.", *d38[0]], sprong=200)] == ["112", "113", "114", "115"]
    lce = pdfwet._kh_companies_opschonen([["Article 1: One", "Text.", "Part 2. Limited Partnerships", "A. Formation of a Company",
                                           "(a) item stays."]])
    assert lce == [["Article 1: One", "Text.", "(a) item stays."]]


def test_register_bron_inventaris_en_citeerregel():
    w = [w for w in register.WETTEN if w.stelsel == "KH"]
    assert [x.wet for x in w] == ["LCE", "D38"] and all(x.id in pdfwet.BRONNEN for x in w)
    assert any(b.stelsel == "KH" for b in gegevensbronnen.BRONNEN)
    inv = bronnen_wereld.per_code()
    assert bronnen_wereld.status(inv["KH"]) == "importer"
    assert all(bronnen_wereld.status(inv[c]) == "geen_bron" for c in ("NP", "YE", "BN"))
    assert ("KH", "D38", "9") in {(r.stelsel, r.wet, r.nummer) for r in herken("art. 9 D38")}
