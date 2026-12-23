"""Engelstalige pdf-wetten (#313): koppen, zijkopjes, hernieuwde nummering; registers en citeerregels van MU en SYC."""
from synoptikon.importers import bronnen_wereld, enwet, register, pdftekst
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken


def test_secties_met_zijkopjes_en_inhoudsopgave():
    paginas = [["ARRANGEMENT OF SECTIONS", "1. Short title", "2. Interpretation"],
               ["PART I - PRELIMINARY", "1. Short title", "This Act may be cited as the Example Act.", "Interpretation",
                "2. In this Act –", "“Court” means the Supreme Court;", "3.(1) Every person has a right.",
                "(2) The right is limited.", "Passed by the National Assembly on 1 May."]]
    a = enwet.artikelen(enwet._regels(paginas))
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Short title"), ("2", "Interpretation"), ("3", None)]
    assert a[0].tekst == "This Act may be cited as the Example Act." and a[0].pad == "PART I PRELIMINARY"
    assert a[2].tekst == "(1) Every person has a right.\n\n(2) The right is limited."


def test_artikelvorm_met_vervallen_reeks():
    regels = ["Article 1", "This is the Code.", "Article 2", "Text of article 1 applies.", "Article 19-143", "[Vacant]",
              "Article 144", "No marriage without consent."]
    a = enwet.artikelen(enwet._regels([regels]), "artikel", 200)
    assert [x.nummer for x in a] == ["1", "2", "144"]


def test_artikelkop_en_eritrea_zonder_bron():
    regels = ["Article 1.  Short Title", "This law may be cited as the Code.", "Article 2. Scope", "It applies to traders."]
    a = enwet.artikelen(enwet._regels([regels]), "artikelkop")
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [("1", "Short Title", "This law may be cited as the Code."),
                                                            ("2", "Scope", "It applies to traders.")]
    assert bronnen_wereld.status(bronnen_wereld.per_code()["ER"]) == "geen_bron"


def test_verwijzing_is_geen_kop_en_opschrift_over_twee_regels():
    a = enwet.artikelen(["1. Consent is free subject to sections 2 and", "9.", "2. Coercion means a threat."])
    assert [x.nummer for x in a] == ["1", "2"] and "9." in a[0].tekst
    a = enwet.artikelen(
        ["Article1.  Company may neither Make", "Loans on its Shares", "A company shall not.", "Article 2 --- Seals", "Seals."], "artikelkop")
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Company may neither Make Loans on its Shares"), ("2", "Seals")]


def test_register_bron_en_inventaris():
    for stelsel, aantal in (("MU", 3), ("SYC", 4), ("TZ", 8), ("SL", 3), ("ET", 1)):
        wetten = [w for w in register.WETTEN if w.stelsel == stelsel]
        assert len(wetten) == aantal and all(w.id in enwet.BRONNEN for w in wetten)
        assert any(b.stelsel == stelsel for b in gegevensbronnen.BRONNEN)
        assert bronnen_wereld.status(bronnen_wereld.per_code()[stelsel]) == "importer"


def test_citeerregels():
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 106 EthComC")} == {("ET", "106", "EthComC")}
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("s. 3 TzLCA")} == {("TZ", "3", "TzLCA")}
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 3 MCA")} == {("MU", "3", "MCA")}
    assert {(r.stelsel, r.nummer, r.wet) for r in herken("art. 1382 SeyCC")} == {("SYC", "1382", "SeyCC")}


def test_kantlijn_in_kleiner_korps_valt_weg():
    class Pagina:
        def extract_text(self, visitor_text):
            identiteit = [1, 0, 0, 1, 0, 0]
            for tekst, y, corps in (("20. (1) No person ", 500, 10), ("Protection from \n", 502, 7.5), ("(2) Nothing.", 480, 10)):
                visitor_text(tekst, identiteit, [1, 0, 0, 1, 0, y], None, corps)

    assert pdftekst._zonder_klein(Pagina(), 9).split("\n") == ["20. (1) No person ", "(2) Nothing."]


def test_rangtelwoord_kopregel_en_eerste_regel_blijven_in_de_tekst():
    class Pagina:
        def extract_text(self, visitor_text):
            identiteit = [1, 0, 0, 1, 0, 0]
            for tekst, corps in (("by 31", 12), ("st March of the year", 7)):
                visitor_text(tekst, identiteit, [1, 0, 0, 1, 0, 500], None, corps)

    assert pdftekst._zonder_klein(Pagina(), 10.5) == "by 31st March of the year"
    paginas = [["No. 7", "Bankruptcy Act", "2009 No. 7", "Bankruptcy Act", f"text {i}"] for i in "abcdefgh"]
    assert "Bankruptcy Act" not in enwet._regels(paginas)
    regels = ["1. This Act may be cited as the Employment and Labour", "Relations Act."]
    assert enwet.artikelen(regels, zonder_kantlijn=True)[0].tekst == " ".join(regels)[3:]
