"""BF, BZ, CV, DM, VU en ZM (#318): parsers op kleine fragmenten (geen netwerk), register, bron en citeerregel."""
from synoptikon.importers import bronnen_wereld, pdba, pdfsecties, pdfwet, register, zmpdf
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def test_bf_voetnoten_en_cijfers_aan_de_artikelnummers():
    paginas = [["TITRE I12 : DES DROITS", "Article premier", "Tous libres démocratiques1;", "", "Chapitre II - Politiques",
                "Article 2", "Deux.", "", "12 La loi constitutionnelle a modifié.", "Article 3 suit la note.", "",
                "Article 314", "Trois.", "Article 3.19 :", "Ingevoegd."]]
    a = pdfwet.artikelen(pdfwet._regels(pdfwet._bf_opschonen(paginas)))
    assert [x.nummer for x in a] == ["1", "2", "3", "3-A"]
    assert a[0].tekst == "Tous libres démocratiques;" and a[0].pad == "TITRE I : DES DROITS"
    assert a[1].tekst == "Deux." and a[1].pad.endswith("CHAPITRE II Politiques")


def test_cv_drukregel_en_bijlage():
    paginas = [["Artigo 1º"], ["Artigo 2º", "Constituição 2010.indd 23 08-10-2010", "ANEXOS", "Hino"]]
    assert pdfwet._cv_opschonen(paginas) == [["Artigo 1º"], ["Artigo 2º"]]


def test_engelse_grondwet_uit_de_tweede_bron():
    pagina = "".join((
        "<p>SCHEDULE 1 TO THE ORDER</p><p>CHAPTER 1</p><p><strong>Life. </strong></p>",
        "<p>1.-(1) A person has rights-</p><ol type=a><li><p>to life;</p></li><li><p>to liberty.</p></li></ol>",
        "<p>Those offices are public offices</p><p><strong>Liberty </strong></p><p><strong>2.</strong> ( I ) See subsection (1).</p>",
        "<p>SCHEDULE 1 TO THE CONSTITUTION</p><p>3. Weg.</p>",
    )).encode("cp1252")
    a, b = pdba.parse(pagina, "Dominica/dominica78").artikelen
    assert (a.nummer, a.opschrift, a.pad) == ("1", "Life", "CHAPTER 1")
    assert a.tekst == ("(1) A person has rights-\n\n(a) to life;\n\n(b) to liberty.\n\n"
                       "Those offices are public offices")
    assert (b.nummer, b.opschrift, b.tekst) == ("2", "Liberty", "(1) See subsection (1).")


def test_zambia_secties_zonder_inhoudsopgave_en_bijlage():
    regels = ["1. Short title", "2. Interpretation", "PART I P P", "1. This Act may be cited as the Act.",
              "GOVERNMENT OF ZAMBIA", "2. In this Act, unless the context otherwise requires, a word means",
              "what the dictionary says, and that is a long sentence to outweigh the contents.", "FIRST SCHEDULE", "3. Weg."]
    a = zmpdf.artikelen(regels)
    assert [x.nummer for x in a] == ["1", "2"] and a[0].pad == "PART I"
    assert a[1].tekst.startswith("In this Act") and a[1].tekst.endswith("contents.")


def test_vanuatu_delen_en_kopregels():
    regels = ["CHAPTER 2 – RIGHTS", "PART I – Fundamental Rights", "1. Rights", "Text.",
              "LAWS OF THE REPUBLIC OF VANUATU", "Consolidated Edition 2020", "More."]
    (a,) = pdfsecties.artikelen(regels)
    assert a.pad == "CHAPTER 2 – RIGHTS › PART I – Fundamental Rights" and "VANUATU" not in a.tekst


def test_register_bron_inventaris_en_citeerregel():
    per = bronnen_wereld.per_code()
    for code, afk in (("BF", "CstBF"), ("CV", "CRCV"), ("VU", "CoVU"), ("ZM", "CAZ"), ("ZM", "ECAZ"),
                      ("BZ", "CoBZ"), ("DM", "CoDM")):
        (w,) = [w for w in register.WETTEN if (w.stelsel, w.wet) == (code, afk)]
        importer = {"pdfwet": pdfwet, "pdfsecties": pdfsecties, "zmpdf": zmpdf}.get(w.importer)
        assert w.id in (importer.BRONNEN if importer else pdba.GRONDWETTEN)
        assert bronnen_wereld.status(per[code]) == "importer"
        assert gegevensbronnen.van((importer.BRONNEN[w.id][0] if importer else pdba.BASIS + w.id + ".html"))
        assert [(r.stelsel, r.wet) for r in herken(f"art. 2 {afk}")] == [(code, afk)]
    assert zmpdf._TUSSENCERTIFICAAT.is_file()


def test_cv_verwijzing_naar_onderdelen_breekt_niet():
    assert pdfwet._tekst(["a) Um;", "b) Nas alíneas b) e", "c) do artigo 178º."]) == "a) Um;\n\nb) Nas alíneas b) e c) do artigo 178º."
