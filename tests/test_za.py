"""ZA: geconsolideerde Justice-pdf's, zonder netwerk in de tests."""
from pathlib import Path

import pytest

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, register, za
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.services import artikelen, dekking, gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def prescription():
    return za.parse(
        (FIX / "za_prescription.pdf").read_bytes(),
        "1969-068",
        titel="Prescription Act 68 of 1969",
    )


def test_prescription_secties_hoofdstukken_en_metadata(prescription):
    per = {a.nummer: a for a in prescription.artikelen}
    assert list(per) == [str(i) for i in range(1, 24)]
    assert per["1"].opschrift == "Acquisition of ownership by prescription"
    assert per["1"].tekst.startswith("Subject to the provisions of this Chapter")
    assert per["1"].pad == "CHAPTER I · ACQUISITION OF OWNERSHIP BY PRESCRIPTION (ss 1-5)"
    assert per["6"].pad == "CHAPTER II · ACQUISITION AND EXTINCTION OF SERVITUDES BY PRESCRIPTION (ss 6-9)"
    assert per["17"].pad == "CHAPTER IV · GENERAL (ss 17-23)"
    assert per["21"].opschrift is None
    assert "repealed by s. 12 of Act 139 of 1992" in per["21"].tekst
    assert prescription.versie == "2025-05-29"
    assert prescription.titel == "Prescription Act 68 of 1969"
    assert prescription.bron_url == "https://www.justice.gov.za/legislation/acts/1969-068.pdf"
    assert prescription.ruw_extensie == "pdf" and prescription.ruw.startswith(b"%PDF")


def test_prescription_verwijdert_voetregels_en_schedule(prescription):
    per = {a.nummer: a for a in prescription.artikelen}
    assert per["23"].opschrift == "Short title and commencement"
    assert per["23"].tekst.endswith("proclamation in the Gazette.")
    assert "LAWS REPEALED" not in per["23"].tekst
    assert all("Juta and Company" not in a.tekst for a in prescription.artikelen)
    assert all("Downloaded:" not in a.tekst for a in prescription.artikelen)


def test_chapters_parts_en_puntnummers(monkeypatch):
    monkeypatch.setattr(za.pdftekst, "regels", lambda data: [[
        "Example Act 1 of 2025", "as amended by", "ACT",
        "CHAPTER 1", "1", "Definitions",  # inhoudsopgave: nummer en titel los
        "CHAPTER 1", "GENERAL (ss 1-2)",
        "Part A", "Interpretation (ss 1)",
        "1. Definitions", "In this Act, unless the context indicates otherwise-",
        "Part B", "Commencement (ss 2)",
        "2. Short title", "This Act is the Example Act.",
        "Schedule 1", "1  Extra item die geen sectie mag worden",
    ], [
        "© 2025 Juta and Company (Pty) Ltd.",
        "Downloaded: T hu May 29 2025 13:03:02 GMT +0200 (South Afric a Standard T ime)",
    ]])

    g = za.parse(b"pdf", "2025-001")

    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("1", "Definitions"), ("2", "Short title")]
    assert g.artikelen[0].pad == "CHAPTER 1 · GENERAL (ss 1-2) › Part A · Interpretation (ss 1)"
    assert g.artikelen[1].pad == "CHAPTER 1 · GENERAL (ss 1-2) › Part B · Commencement (ss 2)"
    assert g.versie == "2025-05-29"


def test_oude_juta_pdf_hoofdgroepen_en_opschriftvoortzetting(monkeypatch):
    monkeypatch.setattr(za.pdftekst, "regels", lambda data: [[
        "ARBITRATION ACT 42 OF 1965", "as amended by", "ACT",
        "DEFINITIONS (s 1)", "1     Definitions", "In this Act, unless the context indicates otherwise-",
        "EFFECT OF ARBITRATION AGREEMENTS (ss 2-3)",
        "2     Binding effect of arbitration agreement in relation", "thereto",
        "(1) Unless the agreement provides otherwise, 180 days shall not elapse.",
        "3     Short title", "This Act is the Arbitration Act.",
        "Page 1 of 1CRIMINAL AND PROCEDURAL LAW",
        "2009/06/05http://juta/nxt/print.asp?NXTScript=nxt/gateway.dll",
    ]])

    g = za.parse(b"pdf", "1965-042")

    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    assert g.artikelen[0].pad == "DEFINITIONS (s 1)"
    assert g.artikelen[1].pad == "EFFECT OF ARBITRATION AGREEMENTS (ss 2-3)"
    assert g.artikelen[1].opschrift == "Binding effect of arbitration agreement in relation thereto"
    assert "180 days shall not elapse" in g.artikelen[1].tekst
    assert g.versie == "2009-06-05"


def test_oorspronkelijke_tekst_en_voetnoot_zijn_geen_nieuwe_sectie(monkeypatch):
    monkeypatch.setattr(za.pdftekst, "regels", lambda data: [[
        "Example Act", "ACT", "CHAPTER 1", "GENERAL (ss 1-2)",
        "1  First section", "The first section ends here.",
        "    2    An indented editorial note, not section two", "",
        "2  Short title", "This Act is the Example Act.",
        "Schedule", "1  Geen extra artikel",
    ], ["Downloaded: T hu May 29 2025 13:03:02 GMT +0200"]])

    g = za.parse(b"pdf", "voorbeeld")

    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("1", "First section"), ("2", "Short title")]
    assert all("editorial note" not in a.tekst for a in g.artikelen)
    assert g.versie == "oorspronkelijke tekst (2025-05-29)"


def test_tekst_behoudt_engelse_afbreekstreepjes():
    assert za._tekst(["A data subject may act for him-", "or herself."]) == "A data subject may act for him- or herself."
    assert za._tekst(["A co-", "operative body."]) == "A cooperative body."


def test_haal_op_gebruikt_de_directe_pdf_url(monkeypatch, prescription):
    gezien = []

    def haal(url):
        gezien.append(url)
        return (FIX / "za_prescription.pdf").read_bytes()

    monkeypatch.setattr(za, "_haal", haal)
    g = za.haal_op("1969-068", titel="Prescription Act 68 of 1969")

    assert gezien == ["https://www.justice.gov.za/legislation/acts/1969-068.pdf"]
    assert len(g.artikelen) == len(prescription.artikelen)
    assert g.titel == "Prescription Act 68 of 1969"


def test_register_bevat_alleen_de_vijf_bewezen_bronnen():
    wetten = [w for w in register.WETTEN if w.stelsel == "ZA"]
    assert [(w.id, w.wet) for w in wetten] == [
        ("1996-108", "Constitution 1996"),
        ("2008-071", "Companies Act 2008"),
        ("2013-004", "POPIA"),
        ("1965-042", "Arbitration Act 1965"),
        ("1969-068", "Prescription Act 1969"),
    ]
    assert all(w.importer == "za" and w.systematiek and _wet_id(w) == w.id for w in wetten)
    assert not {"2008-068", "2002-025", "2005-038"} & {w.id for w in wetten}
    assert {w.wet for w in wetten} <= set(artikelen.ANDERE_WETTEN["ZA"])
    assert artikelen.citeer("ZA", "4", "POPIA") == "s 4 POPIA"


def test_inventaris_en_bronvoorwaarden():
    inv = bronnen_wereld.per_code()["ZA"]
    assert bronnen_wereld.status(inv) == "importer"
    assert "justice.gov.za" in inv.bron and "vijf kernwetten" in inv.reden

    bron = gegevensbronnen.van("https://www.justice.gov.za/legislation/acts/1969-068.pdf")
    assert bron.stelsel == "ZA" and bron.geverifieerd and bron.hergebruik == "nee"
    assert gegevensbronnen.mag_importeren(bron.licentie_url)
    assert not gegevensbronnen.mag_importeren(bron.licentie_url, commercieel=True)


def test_dekking_za_is_beste_bron_met_kanttekening(monkeypatch):
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, stelsel: {"1996-108"})
    with session() as s:
        rij = dekking.meet(s, "ZA")
        assert rij.methode == "beste_bron"
        assert (rij.totaal, rij.aanwezig) == (5, 1)
        assert "geen volledig Zuid-Afrikaans wettenregister" in rij.bron
        assert "Children's Act" in rij.bron
        s.rollback()
