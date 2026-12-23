"""FJ: Laws of Fiji-importer (kleine fixture, geen netwerk), registerregels en citeerregels (#317)."""
from pathlib import Path

from synoptikon.importers import bronnen_wereld, legfiji, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_secties_uit_de_api():
    g = legfiji.parse((FIX / "fj_sga_kort.json").read_bytes(), "2707", titel="Sale of Goods Act 1979")
    assert [a.nummer for a in g.artikelen] == ["3", "4"]
    a = g.artikelen[0]
    assert a.opschrift == "Sale and agreement to sell"
    assert a.pad == "PART 2 SALE OF GOODS › DIVISION 1 CONTRACT OF SALE"
    assert a.tekst.startswith("(1) A contract of sale of goods") and "\n\n(2) A contract" in a.tekst
    assert g.versie == "bijgewerkt 31 May 2019"


def test_grondwet_opschrift_staat_boven_de_sectie():
    regels = ["CHAPTER 1—THE STATE", "CHAPTER 1—THE STATE", "The Republic", " 1. The Republic of Fiji is a State founded on—",
              "(a) common citizenry.", "2", "Religion", " 2. —(1) Religious liberty is a founding principle.", "SCHEDULE", "Weg."]
    a = legfiji.grondwet(regels)
    assert [(x.nummer, x.opschrift) for x in a] == [("1", None), ("2", "Religion")]
    assert a[0].tekst == "The Republic of Fiji is a State founded on—\n\n(a) common citizenry."
    assert a[0].pad == "CHAPTER 1 THE STATE"


def test_register_bron_en_inventaris():
    w = [w for w in register.WETTEN if w.stelsel == "FJ"]
    assert [x.wet for x in w] == ["CFJ", "SGA", "CCA", "FCCCA", "PLA", "LA", "CA"]
    assert all(x.importer == "legfiji" for x in w)
    assert any(b.stelsel == "FJ" for b in gegevensbronnen.BRONNEN)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["FJ"]) == "importer"


def test_citeerregel():
    assert ("FJ", "SGA", "3") in {(r.stelsel, r.wet, r.nummer) for r in herken("s. 3 SGA")}
    assert {(r.stelsel, r.wet) for r in herken("s. 8 CFJ")} == {("FJ", "CFJ")}


def test_grondwet_part_in_kleine_letters():
    a = legfiji.grondwet(["CHAPTER 1—THE STATE", "Part A—GENERAL", "Name", "1. The State.", "Part B—OTHER", "Next", "2. More."])
    assert a[0].tekst == "The State." and a[1].pad == "CHAPTER 1 THE STATE › PART B OTHER"
