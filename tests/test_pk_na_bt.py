"""PK, NA en BT: parser met verzonnen regels (geen netwerk), register, bronregel, inventaris en citeerregels (#312)."""
from synoptikon.importers import bronnen_wereld, pdfinline, pdfwet, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def test_kop_en_tekst_op_een_regel_zonder_inhoudsopgave_en_voetnoten():
    regels = pdfinline._schoon(["CONTENTS", "1. Short title", "It is hereby enacted as follows:", "CHAPTER I", "OF WIDGETS",
                                "11. Short title.__ This Act may be cited.", "1[2A. Widgets. Widgets are free.]",
                                "1Subs. by an Ordinance.", "vervolg van de voetnoot", "Page 2 of 9"]) + pdfinline._schoon(
                                ["3. Repeal.—Gone.", "44. Indemnity. A promise.", "THE SCHEDULE", "45. Weg."])
    a = pdfinline.artikelen(regels)
    assert [x.nummer for x in a] == ["1", "2A", "3", "44"]
    assert (a[0].opschrift, a[0].tekst) == ("Short title", "This Act may be cited.")
    assert a[0].pad == "CHAPTER I OF WIDGETS" and "voetnoot" not in a[1].tekst


def test_opschrift_boven_de_sectie_en_dzongkha_valt_weg():
    regels = pdfinline._schoon(["do hereby enact as follows:", "Title", "1. This Act is the Widget Act.", "བཅའ་ཁྲིམས།",
                                "Supersession", "2. This Act supersedes:", "2.1. the old one."])
    a = pdfinline.artikelen(regels, True)
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Title"), ("2", "Supersession")]
    assert a[0].tekst == "This Act is the Widget Act." and "2.1. the old one." in a[1].tekst


def test_grondwet_na_opschrift_op_de_kopregel():
    lijst = pdfwet.artikelen(["Article 1 Widgets", "", "(1) There shall be widgets.", "SCHEDULE 1", "Oath"])
    a = pdfwet._kop_als_eerste_alinea(lijst)
    assert [(x.opschrift, x.tekst) for x in a] == [("Widgets", "(1) There shall be widgets.")]


def test_register_bron_inventaris_en_citeerregels():
    inv = bronnen_wereld.per_code()
    for stelsel, wetten in (("PK", {"CONST", "CA", "SGA", "CPC", "COA"}), ("NA", {"CONST"}), ("BT", {"CA", "SGA", "EA", "CCPC"})):
        w = [w for w in register.WETTEN if w.stelsel == stelsel]
        assert {x.wet for x in w} == wetten
        assert all(x.id in (pdfinline if x.importer == "pdfinline" else pdfwet).BRONNEN for x in w)
        assert any(b.stelsel == stelsel for b in gegevensbronnen.BRONNEN)
        assert bronnen_wereld.status(inv[stelsel]) == "importer"
    assert ("BT", "CCPC", "109") in {(r.stelsel, r.wet, r.nummer) for r in herken("s. 109 CCPC")}
