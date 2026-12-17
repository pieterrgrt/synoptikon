"""Importer US Code (uscode.house.gov, USLM-XML) en de Amerikaanse citeerregels."""
import io
import zipfile
from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def _herken(t: str) -> list[tuple]:
    from synoptikon.services.artikelen import herken

    return [(r.stelsel, r.nummer, r.wet) for r in herken(t)]


def _fixture_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("usc15.xml", (FIX / "uscode_t15.xml").read_bytes())
    return buf.getvalue()


def test_uscode_parse():
    from synoptikon.importers import uscode

    g = uscode.parse(_fixture_zip(), "usc15")
    assert g.wet_id == "usc15"
    assert g.titel == "Title 15"
    assert g.versie == "Public Law 119-154"
    assert g.ruw_extensie == "zip"
    per = {a.nummer: a for a in g.artikelen}
    assert set(per) == {"1", "1681a"}  # de ingetrokken § 19a ontbreekt
    assert per["1"].opschrift.startswith("Trusts, etc., in restraint of trade illegal")
    assert per["1"].opschrift.endswith("; penalty")
    assert per["1"].pad.startswith("Chapter 1")
    assert "Pub. L." not in per["1"].tekst  # sourceCredit en notes vallen weg
    tekst = per["1681a"].tekst
    assert "(a) Definitions and rules of construction" in tekst
    assert "(b) The term" in tekst
    assert "(1) The term" in tekst
    assert "(A) credit or insurance" in tekst
    assert "Pub. L." not in tekst
    assert "\n" in tekst


def test_usciteerregels():
    assert _herken("15 U.S.C. § 1681a") == [("US", "1681a", "15 U.S.C.")]
    assert _herken("15 U.S.C. § 78dd") == [("US", "78dd", "15 U.S.C.")]
    assert _herken("9 U.S.C. § 10") == [("US", "10", "9 U.S.C.")]
    assert _herken("UCC § 2-401") == [("US", "2-401", "UCC")]


def test_uscode_register():
    from synoptikon.importers import register

    ids = [w.id for w in register.WETTEN if w.importer == "uscode"]
    assert set(ids) == {"usc9", "usc11", "usc15", "usc17", "usc28", "usc35"}
    assert len(ids) == 6
    assert all(w.stelsel == "US" for w in register.WETTEN if w.importer == "uscode")


def test_uscode_gegevensbron():
    from synoptikon.services import gegevensbronnen as gb

    b = gb.van("https://uscode.house.gov/browse/prelim@title15")
    assert b is not None and b.stelsel == "US" and b.hergebruik == "open" and b.geverifieerd


def test_tekst_na_een_voetnoot_blijft():
    from synoptikon.importers import uscode

    xml = ('<uscDoc xmlns="http://xml.house.gov/schemas/uslm/1.0"><section identifier="/us/usc/t15/s2">'
           '<num value="2">§ 2.</num><content>before <note type="footnote">n</note> after the note</content>'
           '</section></uscDoc>')
    assert uscode.parse(xml, "usc15").artikelen[0].tekst == "before after the note"
