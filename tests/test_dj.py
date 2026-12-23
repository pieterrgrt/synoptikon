"""DJ: importer voor het Journal officiel (kleine fixture, geen netwerk), registerregels en citeerregels (#318)."""
from pathlib import Path

from synoptikon.importers import bronnen_wereld, jodj, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_artikelen_en_koppen():
    g = jodj.parse((FIX / "jodj_kort.json").read_bytes(), "1")
    a, b = g.artikelen
    assert (a.nummer, b.nummer) == ("1", "2") and g.versie == "zoals afgekondigd (2008-12-21)"
    assert a.tekst == "La présente loi institue le code.\n\nElle est générale."
    assert a.pad == "TITRE PREMIER DISPOSITIONS GÉNÉRALES"
    assert b.pad == "TITRE PREMIER DISPOSITIONS GÉNÉRALES › CHAPITRE II Des contrats"


def test_register_bron_inventaris_en_citeerregel():
    w = [w for w in register.WETTEN if w.stelsel == "DJ"]
    assert len(w) == 3 and all(x.importer == "jodj" for x in w)
    assert any(b.stelsel == "DJ" for b in gegevensbronnen.BRONNEN)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["DJ"]) == "importer"
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("art. 12 CTD")] == [("DJ", "CTD", "12")]


def test_paragraphe_en_section_in_hoofdletters():
    a = jodj.artikelen(["CHAPITRE III", "Section : 1", "DE LA CONCILIATION", "Article 1 : Un.", "SECTION 2", "DE L'ARBITRAGE", "Article 2 : Deux.",
                        "PARAGRAPHE 2", "DU CONTRÔLE", "Article 3 : Trois."])
    assert [x.tekst for x in a] == ["Un.", "Deux.", "Trois."]
    assert a[1].pad == "CHAPITRE III › SECTION 2 DE L'ARBITRAGE" and a[2].pad.endswith("PARAGRAPHE 2 DU CONTRÔLE")
