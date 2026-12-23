"""Caribische staten (#260): parser met fixture, register, bronregel en inventaris."""
import pytest

from synoptikon.importers import bronnen_wereld, legbs, register
from synoptikon.services import gegevensbronnen

_KOP = ["SALE OF GOODS [CH.337 – 1", "–––––––––––", "[Original Service 2001] STATUTE LAW OF THE BAHAMAS"]
BS_PAGINAS = [
    _KOP + ["CHAPTER 337", "SALE OF GOODS", "ARRANGEMENT OF SECTIONS", "SECTION", "1. Short title.", "PART I",
            "FORMATION OF THE CONTRACT", "Contract of Sale", "2. Sale and agreement to sell.",
            "3. Liability of buyer for neglecting or refusing delivery of", "goods."],
    ["CH.337 – 2] SALE OF GOODS", "STATUTE LAW OF THE BAHAMAS [Original Service 2001]",
     "An Act relating to the sale of goods.", "[Commencement 9th June, 1904]",
     "1. This Act may be cited as the Sale of Goods Act.", "PART I", "FORMATION OF THE CONTRACT", "Contract of Sale",
     "2. (1) A contract of sale of goods is a contract where-", "by the seller transfers the property.",
     "Sale and", "agreement to sell.", "Ch. 2.", "(2) A contract of sale may be absolute or conditional.",
     "37 of 1904", "Short title.", "Sale and", "agreement to sell."],
    _KOP + ["3. When the seller is ready to deliver, the buyer", "is liable.",
            "FIRST SCHEDULE", "Niet meer", "Liability of buyer."],
]


def test_bs_inhoudsopgave_kantlijn_en_delen(monkeypatch):
    monkeypatch.setattr(legbs, "pdf_regels", lambda data: BS_PAGINAS)
    g = legbs.parse(b"%PDF", "S-1904-0037", titel="Sale of Goods Act")
    assert (g.titel, g.versie, g.ruw_extensie) == ("Sale of Goods Act", "2001-01-01", "pdf")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    een, twee, drie = g.artikelen
    assert een.pad is None and een.tekst == "This Act may be cited as the Sale of Goods Act."
    assert twee.opschrift == "Sale and agreement to sell" and twee.pad == "PART I — FORMATION OF THE CONTRACT"
    assert twee.tekst == ("(1) A contract of sale of goods is a contract whereby the seller transfers the property."
                          "\n\n(2) A contract of sale may be absolute or conditional.")
    assert drie.tekst == "When the seller is ready to deliver, the buyer is liable."


def test_bs_id_en_huidige_pdf():
    lijst = ('<a class="npWrap" href="/cms/images/LEGISLATION/AMENDING/1904/1904-0037/1904-0037.pdf">w</a>'
             '<a class="npWrap" href="/cms/images/LEGISLATION/PRINCIPAL/1904/1904-0037/1904-0037_2.pdf">s</a>')
    assert legbs.huidige_pdf(lijst, "S-1904-0037").endswith("/PRINCIPAL/1904/1904-0037/1904-0037_2.pdf")
    with pytest.raises(ValueError):
        legbs._id("../x")
    with pytest.raises(RuntimeError):
        legbs.huidige_pdf("", "S-1904-0037")


def test_register_bronnen_en_inventaris():
    assert {w.wet for w in register.WETTEN if w.stelsel == "BS"} == {"SGA", "LA", "CA"}
    url = "https://laws.bahamas.gov.bs/cms/images/LEGISLATION/PRINCIPAL/1904/1904-0037/1904-0037_1.pdf"
    assert gegevensbronnen.van(url).stelsel == "BS"
    assert gegevensbronnen.mag_importeren(url) and not gegevensbronnen.mag_importeren(url, commercieel=True)
    per = bronnen_wereld.per_code()
    assert bronnen_wereld.status(per["BS"]) == "importer"
    for code in ("AG", "GD", "GY", "JM", "KN", "TT"):
        assert per[code].status == "geen_bron" and per[code].reden
