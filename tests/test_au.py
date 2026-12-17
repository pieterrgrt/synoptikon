"""Importers, citeerregels en register van de Australische uitbreiding (register_au, legau)."""
from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def _herken(t: str) -> list[tuple]:
    from synoptikon.services.artikelen import herken

    return [(r.stelsel, r.nummer, r.wet) for r in herken(t)]


def test_legau_cca():
    from synoptikon.importers import legau

    meta = {"name": "Competition and Consumer Act 2010", "compilationNumber": 168, "registerId": "C2026C00486"}
    g = legau.parse((FIX / "legau_cca.docx").read_bytes(), "C2004A00109", meta)
    assert g.titel == meta["name"]
    assert g.versie == "Compilation No. 168 (C2026C00486)"
    assert g.bron_url == "https://www.legislation.gov.au/C2004A00109/latest/text"
    assert g.ruw_extensie == "docx"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "51ACA"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Short title"
    assert per["1"].pad == "Part I—Preliminary"
    assert "Short title" not in per["1"].tekst  # geen TOC-tekst
    assert per["51ACA"].pad.endswith("Division 1—Definitions")
    assert "affected person means" in per["51ACA"].tekst


def test_australische_verwijzingen():
    assert _herken("s 4 CCA 2010 (Cth)") == [("AU", "4", "CCA 2010 (Cth)")]
    assert _herken("s 18 ACL") == [("AU", "18", "ACL")]


def test_register_au():
    from synoptikon.importers import register

    au = [w for w in register.WETTEN if w.importer == "legau"]
    assert len(au) == 5
    assert {(w.stelsel, w.wet, w.id, w.titel) for w in au} == {
        ("AU", "CCA 2010 (Cth)", "C2004A00109", "Competition and Consumer Act 2010"),
        ("AU", "Corporations Act 2001 (Cth)", "C2004A00818", "Corporations Act 2001"),
        ("AU", "Bankruptcy Act 1966 (Cth)", "C1966A00033", "Bankruptcy Act 1966"),
        ("AU", "Insurance Contracts Act 1984 (Cth)", "C2004A02944", "Insurance Contracts Act 1984"),
        ("AU", "Copyright Act 1968 (Cth)", "C1968A00063", "Copyright Act 1968"),
    }
    assert all(w.systematiek for w in au)
