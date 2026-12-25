"""RW: alleen de Engelse kolom van het drietalige blad (#317)."""
from collections import Counter

from synoptikon.importers import amategeko, bronnen_wereld, register
from synoptikon.importers.amategeko import Stuk
from synoptikon.importers.pdftekst import VET
from synoptikon.services.artikelen import herken


BREED = 842.0


def _blad(*rijen: tuple[float, str, str, str, bool]) -> list[Stuk]:
    """Rijen (y, Kinyarwanda, Engels, Frans, vet) op de marges 77, 310 en 543."""
    return [Stuk(x, y, t, vet) for y, *teksten, vet in rijen for x, t in zip((77, 310, 543), teksten) if t]


def _artikelen(*bladen: list[Stuk]):
    paren = amategeko.margeparen(bladen, BREED)
    woorden = amategeko.woordenschat(s for blad in bladen for s in blad)
    return amategeko.artikelen([r for blad in bladen for r in amategeko.kolom(blad, BREED, paren, woorden)])


def test_opschrift_over_twee_regels_en_secties():
    """#432: vet bepaalt waar het opschrift ophoudt; een sectiekop hoort bij het pad, niet bij het vorige artikel."""
    a = _artikelen(_blad(
        (500, "UMUTWE WA MBERE", "CHAPTER ONE: GENERAL", "CHAPITRE PREMIER", True),
        (488, "", "PROVISIONS", "", True),
        (470, "Ingingo ya mbere", "Article One: Withdrawal of an offer", "Article premier", True),
        (458, "", "proposing multiple contracts", "", True),
        (440, "Iri tegeko", "When an offer contemplates", "Lorsque l’offre", False),
        (428, "rigamije", "a series of contracts:", "envisage", False),
        (416, "1º a", "1º by performance;", "1º b", False),
        (404, "2º a", "2º by promise.", "2º b", False),
        (390, "Icyiciro cya 2", "Section 2: Mutual assent", "Section 2", True),
        (378, "", "of parties", "", True),
        (360, "Ingingo ya 2", "Article 2: Definitions", "Article 2", True),
        (340, "Amagambo", "Terms are defined.", "Termes", False),
        (320, "Kigali", "Kigali, on 24/12/2015", "Kigali", False)))
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Withdrawal of an offer proposing multiple contracts"), ("2", "Definitions")]
    assert a[0].tekst == "When an offer contemplates a series of contracts:\n\n1º by performance;\n\n2º by promise."
    assert a[0].pad == "CHAPTER ONE: GENERAL PROVISIONS"
    assert a[1].pad == "CHAPTER ONE: GENERAL PROVISIONS › Section 2: Mutual assent of parties"
    assert a[1].tekst == "Terms are defined."


def test_spaties_uit_de_plaats_van_de_letters():
    def zin(*stukken, woorden=()):
        return amategeko._zin([Stuk(x, 0, t) for x, t in stukken], Counter(woorden))
    # RwPen art. 153: elk woord in losse stukjes
    assert zin((332.9, "b"), (338.6, "y"), (350.9, "use of "), (393.5, "vio"), (407.6, "l"), (410.7, "e"), (415.5, "n"), (421.0, "ce")) == "by use of violence"
    # uitgevulde regel: de spatie in "Procedure fo" is opgerekt, de woordenschat beslist
    assert zin((401.9, "Procedure fo"), (470, "r filing"), woorden=["for", "filing"]) == "Procedure for filing"
    assert zin((310.1, "Article 13"), (363.8, "4")) == "Article 134"
    # RwPen: "term" en "of" staan zonder ruimte tegen elkaar; "tit" + "le" is één woord
    vaak = ["imprisonment", "term", "of", "tit", "le"] * 20
    assert zin((332.9, "imprisonment for a term"), (440.5, "of not less than"), woorden=vaak) == "imprisonment for a term of not less than"
    assert zin((310, "the tit"), (336.2, "le"), woorden=vaak) == "the title"


def test_zetfouten_worden_gladgestreken():
    """#432: spatie voor een streepje of apostrof, bedragen met een spatie, en een stuk Frans in de Engelse regel."""
    zin = lambda tekst: amategeko._zin([Stuk(0, 0, tekst)], Counter())
    assert zin("a non -officer, fixed -term") == "a non-officer, fixed-term"
    assert zin("(FRW 3,000, 000) and 1, 2") == "(FRW 3,000,000) and 1, 2"
    assert zin("the soldier ’s rank") == "the soldier’s rank"
    assert zin("his/her ment al state") == "his/her mental state"
    assert zin("a person Lor results into") == "a person results into"
    assert zin("Article 4 - Scope") == "Article 4 - Scope"


def test_kolom_verspringt_halverwege_en_bladkop_valt_weg():
    """RwPen art. 153: onderaan het blad schuiven beide kolommen samen op; "(1)" is daar geen nummer van de Franse kolom."""
    blad = [Stuk(300, 560, "Official Gazette no. Special of 27/09/2018", True)]
    for i in range(6):
        blad += [Stuk(333, 500 - 12 * i, f"boven {i}"), Stuk(549, 500 - 12 * i, "haut")]
    for i in range(6):
        blad += [Stuk(318, 400 - 12 * i, "(1)" if i == 3 else f"onder {i}"), Stuk(534, 400 - 12 * i, "bas")]
    blad += [Stuk(335, 364, "year or"), Stuk(519, 364, "a")]
    regels = amategeko.kolom(blad, BREED, amategeko.margeparen([blad], BREED), Counter(["or", "a"]))
    assert regels == [f"boven {i}" for i in range(6)] + ["onder 0", "onder 1", "onder 2", "(1) year or a", "onder 4", "onder 5"]


def test_tikfouten_in_de_koppen():
    kop = [VET + k for k in ("Article One: A", "Artile 2: B", "Article_3: C", "u Article 4: D", "rticle 5: E", "Article 4: F", "Article7: G")]
    a = amategeko.artikelen([r for k in kop for r in (k, "Tekst.")])
    # de tweede "Article 4" staat op de plaats van artikel 6 (zo drukt het staatsblad RwFam 150 en RwCPC 83)
    assert [(x.nummer, x.opschrift) for x in a] == [(str(i), t) for i, t in enumerate("ABCDEFG", 1)]


def test_register_inventaris_en_citeerregel():
    assert len([w for w in register.WETTEN if w.stelsel == "RW"]) == 9
    assert bronnen_wereld.status(bronnen_wereld.per_code()["RW"]) == "importer"
    assert all(bronnen_wereld.status(bronnen_wereld.per_code()[c]) == "geen_bron" for c in ("TH", "MG"))
    assert {(r.stelsel, r.wet, r.nummer) for r in herken("art. 64 RwCont")} == {("RW", "RwCont", "64")}


def test_uitspringende_nummers_horen_bij_hun_eigen_kolom():
    blad = []
    for i in range(6):
        blad += [Stuk(300, 500 - 20 * i, f"{i} english"), Stuk(560, 500 - 20 * i, "francais")]
    blad += [Stuk(282, 380, "1º "), Stuk(300, 380, "stealing"), Stuk(542, 380, "2º"), Stuk(560, 380, "vol")]
    assert amategeko.kolom(blad, BREED, amategeko.margeparen([blad], BREED), Counter())[-1] == "1º stealing"
