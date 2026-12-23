"""US-LA: officiële Louisiana-HTML met een kleine offline zip-fixture."""
import io
import zipfile
from pathlib import Path

import httpx
import pytest

FIX = Path(__file__).parent / "fixtures"


def _fixture():
    return (FIX / "la_cc_kort.zip").read_bytes()


def test_louisiana_parse_artikelen_pad_en_geschiedenis():
    from synoptikon.importers import louisiana

    g = louisiana.parse(_fixture(), "CC", versie="2026-12-18")
    assert g.wet_id == "CC" and g.titel == "Louisiana Civil Code"
    assert g.versie == "2026-12-18" and g.ruw_extensie == "zip" and g.stijl == "Art"
    assert g.bron_url == "https://legis.la.gov/Legis/Laws_Toc.aspx?folder=67&level=Parent"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "24", "25"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Sources of law"
    assert per["1"].tekst == "The sources of law are legislation and custom."
    assert per["1"].pad == "PRELIMINARY TITLE › CHAPTER 1 - GENERAL PRINCIPLES"
    assert per["2"].pad == per["1"].pad  # alleen de eerste pagina herhaalt de koppen
    assert per["24"].pad == "BOOK I. · OF PERSONS › TITLE I. · NATURAL AND JURIDICAL PERSONS"
    assert per["25"].pad == per["24"].pad
    assert per["24"].tekst.startswith("There are two kinds of persons:")
    assert "Acts 1987" not in per["24"].tekst


def test_louisiana_toc_slaat_ingetrokken_artikelen_over():
    from synoptikon.importers import louisiana

    html = '''<table>
    <tr><td><a href="Law.aspx?d=1">CCP 6</a></td><td><a href="Law.aspx?d=1">Text</a></td></tr>
    <tr><td><a href="Law.aspx?d=112226">CCP 7</a></td><td><a href="Law.aspx?d=112226">Repealed by Acts 1997, No. 578, 5.</a></td></tr>
    <tr><td><a href="Law.aspx?d=2">CCP 8</a></td><td><a href="Law.aspx?d=2">More text</a></td></tr>
    </table>'''
    assert louisiana.parse_toc(html, "CCP") == [louisiana.Sectie("6", "1"), louisiana.Sectie("8", "2")]


def test_louisiana_haal_op_maakt_bronzip_zonder_netwerk(monkeypatch):
    from synoptikon.importers import louisiana

    with zipfile.ZipFile(io.BytesIO(_fixture())) as z:
        toc = z.read("toc.html")

        def antwoord(request):
            url = str(request.url)
            if url.startswith(louisiana.TOC.format(folder=67)):
                return httpx.Response(200, content=toc)
            if "LawPrint.aspx?d=" in url:
                document_id = url.rsplit("=", 1)[1]
                return httpx.Response(200, content=z.read(f"artikelen/{document_id}.html"))
            return httpx.Response(404)

        monkeypatch.setattr(louisiana, "client",
                            lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord), **kw))
        g = louisiana.haal_op("CC")

    assert [a.nummer for a in g.artikelen] == ["1", "2", "24", "25"]
    with zipfile.ZipFile(io.BytesIO(g.ruw)) as z:
        assert z.read("toc.html") == toc
        assert len(z.namelist()) == 5
    assert louisiana.parse(g.ruw, "CC").artikelen[2].pad == g.artikelen[2].pad


def test_louisiana_register_stelsel_en_bron():
    from synoptikon.importers import bronnen_wereld
    from synoptikon.importers.register import WETTEN
    from synoptikon.seed.regios import VOORSTEL_PER_TAAL
    from synoptikon.seed.stelsels import SOORT
    from synoptikon.services import gegevensbronnen as gb

    la = [w for w in WETTEN if w.stelsel == "US-LA"]
    assert [(w.id, w.wet, w.importer) for w in la] == [("CC", None, "louisiana"), ("CCP", "La. C.C.P.", "louisiana")]
    assert all(w.systematiek for w in la)
    assert SOORT["US-LA"] == "deelstaat"
    assert bronnen_wereld.status(bronnen_wereld.per_code()["US-LA"]) == "importer"
    assert all("US-LA" not in codes for codes in VOORSTEL_PER_TAAL.values())
    b = gb.van("https://legis.la.gov/Legis/LawPrint.aspx?d=108528")
    assert b is not None and b.stelsel == "US-LA" and b.hergebruik == "onbekend"


def test_louisiana_citeerregels():
    from synoptikon.services.artikelen import citeer, herken

    def een(tekst):
        (r,) = herken(tekst)
        return r.stelsel, r.nummer, r.wet

    assert een("La. C.C. art. 2315") == ("US-LA", "2315", None)
    assert een("La. C.C.P. art. 74.3.1") == ("US-LA", "74.3.1", "La. C.C.P.")
    assert citeer("US-LA", "2315") == "La. C.C. art. 2315"
    assert citeer("US-LA", "1", "La. C.C.P.") == "La. C.C.P. art. 1"


def test_louisiana_lege_paginas_paragraafkop_en_verplaatsingsnoot():
    from synoptikon.importers import louisiana

    pagina = '<span id="LabelDocument"><div>{}</div></span>'
    toc = """<tr><td><a href="Law.aspx?d=1">CCP 1067</a></td><td><a href="Law.aspx?d=1">Redesignated to C.C.P. Art. 1041</a></td></tr>
    <tr><td><a href="Law.aspx?d=2">CCP 2</a></td><td><a href="Law.aspx?d=2">Gewone titel</a></td></tr>"""
    assert louisiana.lege_rijen(toc) == {"1"}
    p = louisiana._Code()
    assert p.voeg_toe(pagina.format("<br>"), "1067", True) is False
    p.voeg_toe(pagina.format("<p>&sect;3433.  Affidavit</p><p>A. Tekst.</p><p>&sect;1. Onderdeel.</p>"), "3433")
    p.voeg_toe(pagina.format("<p>Art. 160.  Redesignated as Code of Civil Procedure Article 158.</p>"), "160")
    assert [(a.nummer, a.tekst) for a in p.artikelen] == [
        ("3433", "A. Tekst.\n\n§1. Onderdeel."), ("160", "Redesignated as Code of Civil Procedure Article 158.")]
    with pytest.raises(ValueError):
        p.voeg_toe(pagina.format("<br>"), "2")


def test_louisiana_twee_versies_kiest_de_geldende():
    from synoptikon.importers import louisiana

    p = louisiana._Code()
    p.voeg_toe('<span id="LabelDocument">'
               "<p>NOTE:  Art. 783 eff. until Jan. 1, 2025. See Acts 2024.</p><p>Art. 783. Oud</p><p>Oude tekst.</p>"
               "<p>NOTE:  Art. 783 eff. Jan. 1, 2025. See Acts 2024.</p><p>Art. 783. Nieuw</p><p>Nieuwe tekst.</p></span>", "783")
    assert [(a.opschrift, a.tekst) for a in p.artikelen] == [("Nieuw", "Nieuwe tekst.")]


def test_us_houdt_bestaande_verwijzingen_naar_statelijke_codes():
    from synoptikon.services.artikelen import citeer, herken

    for tekst, staat, wet in (("La. C.C. art. 2315", "US-LA", "La. C.C."), ("Cal. Civ. Code § 1542", "US-CA", "Cal. Civ. Code")):
        (oud,) = herken(tekst, "US")
        assert oud.wet == wet
        assert [r.stelsel for r in herken(tekst)] == [staat]
    assert citeer("US", "2315", "La. C.C.") == "La. C.C. art. 2315"
