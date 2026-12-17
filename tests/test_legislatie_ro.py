"""RO: Portal Legislativ (legislatie.just.ro), kleine HTML-fixture en register."""
from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def test_legislatie_ro_artikelen_koppen_en_noten():
    from synoptikon.importers import legislatie_ro

    data = (FIX / "ro_codcivil.html").read_bytes()
    g = legislatie_ro.parse(data, "109884")
    assert g.versie == "2026-05-03"
    assert g.ruw_extensie == "html" and g.stijl == "Art"
    assert g.bron_url == "https://legislatie.just.ro/Public/DetaliiDocument/109884"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    per = {a.nummer: a for a in g.artikelen}
    a1 = per["1"]
    assert a1.opschrift == "Izvoarele dreptului civil"
    assert a1.pad == "Titlul PRELIMINAR · Despre legea civilă › Capitolul I · Dispoziții generale"
    assert a1.tekst.startswith("(1) Sunt izvoare ale dreptului civil legea")
    assert len(a1.tekst.split("\n\n")) >= 2
    for a in g.artikelen:
        assert "Notă" not in a.tekst
        assert "Dispozițiile de punere în aplicare" not in a.tekst
        assert "+" not in a.tekst
        assert a.pad == "Titlul PRELIMINAR · Despre legea civilă › Capitolul I · Dispoziții generale"


def test_register_ro_telt_zeven_wetten():
    from synoptikon.importers import register

    ro = [w for w in register.WETTEN if w.stelsel == "RO"]
    assert len(ro) == 7
    assert all(w.importer == "legislatie_ro" for w in ro)
    assert {w.id for w in ro} == {"109884", "47355", "140271", "109855", "120611", "798", "41627"}
    assert next(w for w in ro if w.wet is None).titel == "Codul civil (Legea nr. 287/2009)"
