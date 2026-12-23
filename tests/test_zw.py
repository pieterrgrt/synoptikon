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
    assert [x.wet for x in w] == ["CZ"] and w[0].id in pdfsecties.BRONNEN
    assert any(b.stelsel == "ZW" for b in gegevensbronnen.BRONNEN)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["ZW"]) == "importer"
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("s. 56 CZ")] == [("ZW", "CZ", "56")]
