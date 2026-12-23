"""PK en BT: parser met verzonnen regels (geen netwerk), register, bronregel, inventaris en citeerregels (#312)."""
from synoptikon.importers import bronnen_wereld, pdfinline, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def test_kop_en_tekst_op_een_regel_zonder_inhoudsopgave_en_voetnoten():
    regels = pdfinline._schoon(["CONTENTS", "1. Short title", "It is hereby enacted as follows:", "CHAPTER I", "OF WIDGETS",
                                "11. Short title.__ This Act may be cited.", "1[2A. Widgets. Widgets are free.]",
                                "1Subs. by an Ordinance.", "vervolg van de voetnoot", "Page 2 of 9"]) + pdfinline._schoon(
                                ["3. Repeal.—Gone.", "46. Indemnity. A promise.", "THE SCHEDULE", "47. Weg."])
    a = pdfinline.artikelen(regels)
    assert [x.nummer for x in a] == ["1", "2A", "3", "46"]
    assert (a[0].opschrift, a[0].tekst) == ("Short title", "This Act may be cited.")
    assert a[0].pad == "CHAPTER I OF WIDGETS" and "voetnoot" not in a[1].tekst


def test_opschrift_boven_de_sectie_en_dzongkha_valt_weg():
    regels = pdfinline._schoon(["do hereby enact as follows:", "Title", "1. This Act is the Widget Act.", "བཅའ་ཁྲིམས།",
                                "Supersession", "2. This Act supersedes:", "2.1. the old one."])
    a = pdfinline.artikelen(regels, True)
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Title"), ("2", "Supersession")]
    assert a[0].tekst == "This Act is the Widget Act." and "2.1. the old one." in a[1].tekst


def test_vormen_uit_de_bronnen():
    """Fragmenten in de vorm van de echte pdf's: dubbele haken, voetnootcijfer aan het nummer, bijlage, paginakop, hoofdletters."""
    pk = pdfinline.artikelen(pdfinline._schoon([
        "do hereby adopt, enact and give to ourselves", "1. State.__ Text.", "1[ 2[2. Government.__ Text.",
        "13. Senate.__ Text.", "3[3AAA. Widgets.__ Text.", "1[4, Appeals.__ Text.", "1[ANNEX", "Weg."]))
    assert [x.nummer for x in pk] == ["1", "2", "3", "3AAA", "4"] and "Weg" not in pk[-1].tekst
    paginas = [[f"The Widget Act of Bhutan 2013 {n}", f"{n}. A widget shall", "be round.", f"The end of page {n}."]
               for n in range(1, 6)]
    paginas[0] = ["do hereby enact as follows:", "CHaPTeR I", "PRelIMINaRY", *paginas[0][1:]]  # eerste pagina: geen kop
    paginas[-1] += ["Done at the 79 th Session of the Assembly", "TABLE OF CONTENTS"]
    bt = pdfinline.artikelen(pdfinline._zonder_paginakoppen(paginas), True)
    assert [x.nummer for x in bt] == ["1", "2", "3", "4", "5"] and bt[0].pad == "CHaPTeR I PRelIMINaRY"
    assert not any("Widget Act" in x.tekst + (x.opschrift or "") for x in bt) and "Session" not in bt[-1].tekst


def test_register_bron_inventaris_en_citeerregels():
    inv = bronnen_wereld.per_code()
    for stelsel, wetten in (("PK", {"CONST", "CA", "SGA", "CPC", "COA"}), ("BT", {"CA", "SGA", "EA", "CCPC"})):
        w = [w for w in register.WETTEN if w.stelsel == stelsel]
        assert {x.wet for x in w} == wetten and all(x.id in pdfinline.BRONNEN for x in w)
        assert any(b.stelsel == stelsel for b in gegevensbronnen.BRONNEN)
        assert bronnen_wereld.status(inv[stelsel]) == "importer"
    assert bronnen_wereld.status(inv["NA"]) == "geen_bron"
    assert ("BT", "CCPC", "109") in {(r.stelsel, r.wet, r.nummer) for r in herken("s. 109 CCPC")}
