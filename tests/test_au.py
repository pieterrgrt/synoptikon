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


def _epub(*paragrafen: tuple[str, str]) -> bytes:
    import io
    import zipfile

    html = "<html><body><div>" + "".join(f'<p class="{k}"><span>{t}</span></p>' for k, t in paragrafen) + "</div></body></html>"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("OEBPS/document_1/document_1.html", html)
    return buf.getvalue()


def test_legau_leest_epub_als_het_word_bestand_een_doc_is():
    from synoptikon.importers import legau

    data = _epub(("ShortT", "Test Act 1961"), ("TOC5", "1 Short title"), ("ActHead2", "Part 1—Preliminary"),
                 ("ActHead5", "1&#160; Short title [see Note 1]"), ("subsection", "This Act may be cited as the Test Act."),
                 ("ActHead5", "2  Commencement"), ("subsection", "This Act commences on <br/>Royal Assent."),
                 ("NotesSection", "Endnotes"), ("ActHead5", "3 Noot"), ("subsection", "hoort niet bij de wet"))
    g = legau.parse(data, "C1961A00086", {"name": "Test Act 1961", "compilationNumber": 3, "registerId": "C2012C00001"})
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    assert g.artikelen[0].opschrift.startswith("Short title")
    assert g.artikelen[0].pad == "Part 1—Preliminary"
    assert g.artikelen[0].tekst == "This Act may be cited as the Test Act."
    assert g.artikelen[1].tekst == "This Act commences on Royal Assent."
    assert g.ruw_extensie == "epub"


def test_legau_herkent_een_doc_aan_de_inhoud():
    import pytest

    from synoptikon.importers import legau

    for data in (bytes.fromhex("d0cf11e0a1b11ae1") + b"\x00" * 100, b"<html>geen zip</html>", b""):
        with pytest.raises(legau.OnleesbaarFormaat):
            legau.parse(data, "X")


def test_legau_haal_op_valt_terug_op_epub(monkeypatch):
    import contextlib

    from synoptikon.importers import legau

    epub = _epub(("ActHead5", "1  Short title"), ("subsection", "Tekst."))
    gevraagd: list[str] = []

    class R:
        def __init__(self, status=200, content=b"", js=None):
            self.status_code, self.content, self._js = status, content, js or {}

        def raise_for_status(self): ...
        def json(self): return self._js

    class C:
        def get(self, url):
            if "versions/Find" in url:
                return R(js={"name": "Test Act", "compilationNumber": 1, "registerId": "C1"})
            formaat = "Epub" if "format='Epub'" in url else "Word"
            gevraagd.append(formaat)
            if "volumeNumber=1," in url:
                return R(404)
            return R(content=epub if formaat == "Epub" else bytes.fromhex("d0cf11e0a1b11ae1") + b"\x00" * 20)

    monkeypatch.setattr(legau, "client", lambda **kw: contextlib.nullcontext(C()))
    monkeypatch.setattr(legau.time, "sleep", lambda s: None)
    g = legau.haal_op("C1961A00086")
    assert [a.nummer for a in g.artikelen] == ["1"]
    assert "Word" in gevraagd and "Epub" in gevraagd
