"""RW: alleen de Engelse kolom van het drietalige blad (#317)."""
from synoptikon.importers import amategeko, bronnen_wereld, enwet, register
from synoptikon.services.artikelen import herken


def test_middelste_kolom_en_artikelkoppen():
    stukken = [(74, 500, "Ingingo ya mbere"), (317, 500, "Article One"), (375, 500, ": Purpose of this Law"), (551, 500, "Article premier"),
               (317, 480, "This Law governs contracts."), (317, 460, "Article 2: Definitions"), (317, 440, "Terms are defined."), (551, 440, "Termes")]
    regels = amategeko.kolom(stukken, 842)
    assert regels[0] == "Article One: Purpose of this Law" and "Termes" not in " ".join(regels)
    a = enwet.artikelen(enwet._regels(amategeko._genummerd([regels])), "artikelkop")
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [("1", "Purpose of this Law", "This Law governs contracts."),
                                                            ("2", "Definitions", "Terms are defined.")]


def test_tikfouten_in_de_koppen():
    assert amategeko._genummerd([["Article32: A", "Article_81: B", "u Article 138: C"]]) == [["Article 32: A", "Article 81: B", "Article 138: C"]]


def test_register_inventaris_en_citeerregel():
    assert len([w for w in register.WETTEN if w.stelsel == "RW"]) == 9
    assert bronnen_wereld.status(bronnen_wereld.per_code()["RW"]) == "importer"
    assert all(bronnen_wereld.status(bronnen_wereld.per_code()[c]) == "geen_bron" for c in ("TH", "MG"))
    assert {(r.stelsel, r.wet, r.nummer) for r in herken("art. 64 RwCont")} == {("RW", "RwCont", "64")}


def test_uitspringende_nummers_horen_bij_hun_eigen_kolom():
    stukken = []
    for i in range(6):
        y = 500 - 20 * i
        stukken += [(300, y, f"{i} english"), (560, y, "francais")]
    stukken += [(282, 500 - 20 * 6, "1º "), (300, 500 - 20 * 6, "stealing"), (542, 500 - 20 * 6, "2º"), (560, 500 - 20 * 6, "vol")]
    assert amategeko.kolom(stukken, 842, zoek=True)[-1] == "1º stealing"
