"""ZW: secties uit een pdf (kleine fixture, geen netwerk), registerregels en citeerregels (#318)."""
from pathlib import Path

from synoptikon.importers import bronnen_wereld, pdfsecties, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_secties_zonder_inhoudsopgave_voetnoot_en_bijlage():
    a = pdfsecties.artikelen((FIX / "pdfsecties_kort.txt").read_text().split("\n"))
    assert [x.nummer for x in a] == ["1", "2", "3"]
    assert a[0].pad == "CHAPTER 1 FOUNDING PROVISIONS"
    assert a[1].opschrift == "Supremacy of Constitution" and a[1].tekst.endswith("conduct inconsistent with it is invalid.")
    assert a[2].tekst == "Any reference is to a Chapter."


def test_register_bron_inventaris_en_citeerregel():
    w = [w for w in register.WETTEN if w.stelsel == "ZW"]
    assert [x.wet for x in w] == ["CoZ", "COBEA", "CPAZW", "CDPAZW", "LAZW", "MAZW", "DRAZW", "CLCRA"]
    assert all(x.id in pdfsecties.BRONNEN for x in w)
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("s. 12C LAZW")] == [("ZW", "LAZW", "12C")]
    assert any(b.stelsel == "ZW" for b in gegevensbronnen.BRONNEN)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["ZW"]) == "importer"
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("s. 56 CoZ")] == [("ZW", "CoZ", "56")]


def test_tweeregelig_opschrift_preambule_en_bijlage_met_ondertitel():
    regels = ["CHAPTER 1", "ONE", "1 Death or", "resignation of Vice-", "President", "Text,1 here.", "CHAPTER 14", "LOCAL", "PREAMBLE",
              "Whereas it is desirable.", "2 Devolution", "Powers devolve.", "FIRST SCHEDULE (Section 4) FLAG", "Weg."]
    a = pdfsecties.artikelen(regels)
    assert a[0].opschrift == "Death or resignation of Vice-President" and a[0].tekst == "Text, here."
    assert a[1].pad == "CHAPTER 14 LOCAL" and a[1].tekst == "Powers devolve."


def test_voetnoot_met_datum_valt_weg():
    a = pdfsecties.artikelen(["1 Definitions", "In this Constitution—", "2 The 22nd August, 2013, when the President elected at the first elections was sworn in.", "“Act” means an Act."])
    assert "22nd August" not in a[0].tekst and "means an Act" in a[0].tekst


def test_kopregels_en_wijzigingsnoten_van_veritas_vallen_weg(monkeypatch):
    tekst = ["1 Short title", "This Act may be cited as the Consumer Protection Act [Chapter 14:44].", "2 Interpretation", "In this Act—",
             "No. 5/2019 Consumer Protection Cap. 14:44", "“goods” means anything marketed;",
             "[Definition inserted by section 2 of Act 17 of 2002]", "3 Amendment of Cap. 9:23", "The Code is amended."]
    monkeypatch.setattr(pdfsecties.pdftekst, "regels", lambda data: [tekst])
    a = pdfsecties.parse(b"", "zw-consumer").artikelen
    assert [x.nummer for x in a] == ["1", "2", "3"] and a[0].tekst.endswith("[Chapter 14:44].")
    assert "No. 5/2019" not in a[1].tekst and "inserted" not in a[1].tekst
    assert a[2].opschrift == "Amendment of Cap. 9:23"


def test_opschrift_op_provisions_of_this_act():
    a = pdfsecties.artikelen(["1 Title", "Een.", "2 Alteration of fees and certain provisions of this Act.", "Twee.", "3 Last", "This is read as 1.", "Drie."])
    assert [x.nummer for x in a] == ["1", "2", "3"] and a[1].tekst == "Twee."
