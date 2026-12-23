"""Caribische staten (#260): parser met fixture, register, bronregel en inventaris."""
import pytest

from synoptikon.importers import bronnen_wereld, legbs, register
from synoptikon.services import gegevensbronnen

# (regel, inspringing): de kantlijnletter valt al in `_bladzijden` weg, wat hier staat is de tekst zelf
TOC = ["CHAPTER 337", "ARRANGEMENT OF SECTIONS", "SECTION", "1. Short title.", "PART I", "FORMATION OF THE CONTRACT",
       "Contract of Sale", "2. Sale and agreement to sell.", "Actions for Damages in respect of Personal Injuries and",
       "Companies", "3. Liability of buyer for neglecting or refusing delivery of", "goods.",
       "[Commencement 9th June, 1904]"]
BS_PAGINAS = [
    [("[Commencement 9th June, 1904]", 90.0), ("1. This Act may be cited as the Sale of Goods Act.", 28.0),
     ("PART I", 120.0), ("FORMATION OF THE CONTRACT", 45.0), ("Contract of Sale", 100.0),
     ("2. (1) A contract of sale of goods is a contract where-", 28.0), ("by the seller transfers the property until", 0.0),
     ("delivery.", 0.0), ("(2) It does not apply to private", 28.0), ("companies.", 0.0),
     ("Actions for Damages in respect of Personal Injuries and", 8.0)],
    [("3. When the seller is ready to deliver, the buyer", 28.0), ("is liable.", 0.0), ("FIRST SCHEDULE", 100.0),
     ("Niet meer", 0.0)],
]


def test_bs_inhoudsopgave_tussenkoppen_en_delen(monkeypatch):
    monkeypatch.setattr(legbs, "pdf_regels", lambda data: [TOC])
    monkeypatch.setattr(legbs, "_bladzijden", lambda data: BS_PAGINAS)
    g = legbs.parse(b"%PDF", "S-1904-0037", titel="Sale of Goods Act")
    assert (g.titel, g.ruw_extensie) == ("Sale of Goods Act", "pdf")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    een, twee, drie = g.artikelen
    assert een.pad is None and een.tekst == "This Act may be cited as the Sale of Goods Act."
    assert twee.opschrift == "Sale and agreement to sell" and twee.pad == "PART I — FORMATION OF THE CONTRACT"
    # korte slotregels die ook in een kop voorkomen ("delivery.", "companies.") blijven; de lange tussenkop valt weg
    assert twee.tekst == ("(1) A contract of sale of goods is a contract whereby the seller transfers the property"
                          " until delivery.\n\n(2) It does not apply to private companies.")
    assert drie.tekst == "When the seller is ready to deliver, the buyer is liable."


def test_bs_kopregels_met_hoofdstukletter():
    for regel in ("UNFAIR TERMS IN CONSUMER CONTRACTS [CH.337B – 3", "CH.337B – 2] UNFAIR TERMS IN CONSUMER CONTRACTS",
                  "SALE OF GOODS [CH.337 – 1", "INTERPRETATION AND GENERAL CLAUSES [CH.2 – 12A",
                  "CH.2 –12B] INTERPRETATION AND GENERAL CLAUSES", "[The next page is 12B]", "LRO 1/2008 STATUTE LAW OF THE BAHAMAS"):
        assert legbs._KOPREGEL.match(regel)


def test_bs_id_en_huidige_pdf():
    lijst = ('<a class="npWrap" href="/cms/images/LEGISLATION/AMENDING/1904/1904-0037/1904-0037.pdf">w</a>'
             '<a class="npWrap" href="/cms/images/LEGISLATION/PRINCIPAL/1904/1904-0037/1904-0037_2.pdf">s</a>')
    assert legbs.huidige_pdf(lijst, "S-1904-0037").endswith("/PRINCIPAL/1904/1904-0037/1904-0037_2.pdf")
    with pytest.raises(ValueError):
        legbs._id("../x")
    with pytest.raises(RuntimeError):
        legbs.huidige_pdf("", "S-1904-0037")


def test_register_bronnen_en_inventaris():
    assert {w.wet for w in register.WETTEN if w.stelsel == "BS"} == {
        "SGA", "LA", "CA", "SCA", "SOF", "UTCCA", "ECTA", "EA", "CNA", "FAA", "IGCA"}
    url = "https://laws.bahamas.gov.bs/cms/images/LEGISLATION/PRINCIPAL/1904/1904-0037/1904-0037_1.pdf"
    assert gegevensbronnen.van(url).stelsel == "BS"
    assert gegevensbronnen.mag_importeren(url) and not gegevensbronnen.mag_importeren(url, commercieel=True)
    per = bronnen_wereld.per_code()
    assert bronnen_wereld.status(per["BS"]) == "importer"
    for code in ("AG", "GD", "GY", "JM", "KN", "TT"):
        assert per[code].status == "geen_bron" and per[code].reden
