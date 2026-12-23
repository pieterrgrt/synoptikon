from synoptikon.importers import grondwetpdf, pdba


def test_kenia_kopje_staat_voor_het_nummer():
    regels = ["THE CONSTITUTION OF KENYA", "Sovereignty of the people.", "1. (1) All sovereign power belongs",
              "to the people.", "(2) They may exercise it—", "(a) directly.", "Supremacy of this",
              "Constitution.", "CHAPTER ONE—THE REPUBLIC", "Declaration of the", "Republic.", "2. Kenya is a republic.",
              "FIRST SCHEDULE", "3. Counties."]
    a = grondwetpdf.artikelen("ke-constitution", regels)
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Sovereignty of the people"), ("2", "Declaration of the Republic")]
    assert a[0].tekst.startswith("(1) All sovereign power belongs to the people.\n\n(2)")
    assert a[1].pad == "CHAPTER ONE — THE REPUBLIC"


def test_moldavie_slaat_de_inhoudsopgave_over():
    regels = ["Article 1. The State", "Title I", "GENERAL PRINCIPLES", "Article 1", "The State",
              "(1) Moldova is a state.", "Article 2", "Sovereignty", "(1) It resides with the people.",
              "Title II", "RIGHTS", "Article 3", "Equality", "All are equal."]
    a = grondwetpdf.artikelen("md-constitution", regels)
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "The State"), ("2", "Sovereignty"), ("3", "Equality")]
    assert a[0].pad == "Title I GENERAL PRINCIPLES" and a[2].pad == "Title II RIGHTS"


def test_colombiaans_rangteken_als_letter():
    data = "<p>ARTICULO 1o. Colombia es un Estado.</p><p>ARTICULO 2o. Son fines del Estado.</p>".encode()
    assert [x.nummer for x in pdba.parse(data, "Colombia/vigente").artikelen] == ["1", "2"]
