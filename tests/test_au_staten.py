"""AU-SA, AU-WA en AU-TAS: parsers met fixture, lokale import en inventaris van de Australische staten (#236)."""
from pathlib import Path

import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, legnt, legsa, legtas, legwa, register, store
from synoptikon.models import Wettekst
from synoptikon.services import gegevensbronnen

FIX = Path(__file__).parent / "fixtures"

SA_REGELS = [[
    "Version: 12.12.2008", "Published under the Legislation Revision and Publication Act 2002 1", "South Australia",
    "Sale of Goods Act 1895", "An Act for codifying the law relating to the sale of goods.", "", "Contents",
    "Part A1—Preliminary", "A1 Short title", "The Parliament of South Australia enacts as follows:",
    "Part A1—Preliminary", "A1—Short title", "This Act may be cited as the Sale of Goods Act 1895.",
    "A2—Interpretation", " (1) In this Act, unless the context otherwise requires—", "action includes counter-claim and set-off;",
    "goods include all chattels personal other than things in action and money. The term",
    "includes emblements and growing crops.",
    "Part 1—Formation of the contract", "Division 1—Contract of sale", "1—Sale and agreement to sell",
    " (1) A contract of sale of goods is a contract whereby the seller transfers the property in goods.",
], [
    "", "12.12.2008—Sale of Goods Act 1895", "Formation of the contract—Part 1", "Contract of sale—Division 1",
    "Published under the Legislation Revision and Publication Act 2002 2",
    " (2) A contract of sale may be absolute or conditional.", "13—Sale by description",
    "Where there is a contract for the sale of goods by description, there is an implied",
    "condition that the goods shall correspond with the description.",
    "Schedule—Imperial Acts of no force or effect in South Australia", "60—Niet meer",
]]


def test_wa_secties_koppen_en_delen():
    g = legwa.parse((FIX / "au_wa_sale_of_goods_kort.html").read_bytes(), "a726")
    assert (g.wet_id, g.ruw_extensie, g.titel) == ("a726", "html", "Sale of Goods Act 1895")
    assert g.bron_url == "https://www.legislation.wa.gov.au/legislation/statutes.nsf/law_a726.html"
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Sale and agreement to sell"
    assert per["1"].pad == "Part I — Formation of the contract › Division 1 — Contract of sale"
    assert per["1"].tekst.startswith("(1) A contract of sale of goods is a contract whereby")
    assert "necessaries" in per["2"].tekst
    assert per["3"].pad.endswith("Division 2 — Formalities of the contract")


def test_wa_huidige_consolidatie_en_id():
    pagina = "<tr><td>old</td><td>Ended</td><td><a href='RedirectURL?OpenAgent&amp;query=mrdoc_1.htm'>x</a></td></tr>" \
             "<tr><td class='current'>Current</td><td><a href='RedirectURL?OpenAgent&amp;query=mrdoc_19856.htm'>y</a></td></tr>"
    assert legwa.huidig_document(pagina) == "mrdoc_19856.htm"
    assert legwa._id("a726") == "a726"
    with pytest.raises(ValueError):
        legwa._id("../x")
    with pytest.raises(RuntimeError):
        legwa.parse(b"<html><body><p>niets</p></body></html>", "a726")


def test_tas_secties_koppen_en_delen():
    g = legtas.parse((FIX / "au_tas_sale_of_goods_kort.html").read_bytes(), "act-1896-014")
    assert (g.wet_id, g.ruw_extensie, g.titel) == ("act-1896-014", "html", "Sale of Goods Act 1896")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3", "4"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Short title" and per["1"].pad == "PART I - Formation of the Contract"
    assert per["3"].tekst.startswith("(1) In this Act, unless the contrary intention appears")
    assert "buyer means a person who buys" in per["3"].tekst
    assert "Section 3" not in per["3"].tekst  # wijzigingsnoten vallen weg
    assert legtas._id("act-1896-014") == "act-1896-014"
    with pytest.raises(ValueError):
        legtas._id("../x")
    with pytest.raises(RuntimeError):
        legtas.parse(b"<html></html>", "act-1896-014")


def test_sa_pdfregels(monkeypatch):
    monkeypatch.setattr(legsa, "pdf_regels", lambda data: SA_REGELS)
    g = legsa.parse(b"%PDF", "sale-of-goods-act-1895")
    assert (g.wet_id, g.ruw_extensie, g.titel, g.versie) == ("sale-of-goods-act-1895", "pdf", "Sale of Goods Act 1895", "2008-12-12")
    assert [a.nummer for a in g.artikelen] == ["A1", "A2", "1", "13"]  # inhoudsopgave, lopende koppen en bijlage vallen weg
    per = {a.nummer: a for a in g.artikelen}
    assert per["A1"].pad == "Part A1—Preliminary" and per["A1"].tekst == "This Act may be cited as the Sale of Goods Act 1895."
    assert "goods include all chattels personal other than things in action and money. The term includes emblements" in per["A2"].tekst
    assert per["1"].pad == "Part 1—Formation of the contract › Division 1—Contract of sale"
    assert "(2) A contract of sale may be absolute or conditional." in per["1"].tekst
    assert per["13"].tekst.endswith("correspond with the description.") and "Niet meer" not in per["13"].tekst
    assert legsa._id("sale-of-goods-act-1895") == "sale-of-goods-act-1895"
    with pytest.raises(ValueError):
        legsa._id("../x")


def test_lokale_import_van_fixtures():
    g = {"AU-WA": legwa.parse((FIX / "au_wa_sale_of_goods_kort.html").read_bytes(), "a726"),
         "AU-TAS": legtas.parse((FIX / "au_tas_sale_of_goods_kort.html").read_bytes(), "act-1896-014")}
    with database.session() as s:
        for code, geparseerd in g.items():
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == code))
            s.commit()
            w = store.sla_op(s, code, geparseerd, wet="SGA")
            assert (w.stelsel_code, w.aantal) == (code, len(geparseerd.artikelen))
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == code))
            s.commit()


def test_register_bronnen_en_inventaris():
    assert {w.wet for w in register.WETTEN if w.stelsel == "AU-SA"} == {"SGA", "LAA", "FTA", "CLA"}
    assert {w.wet for w in register.WETTEN if w.stelsel == "AU-WA"} == {"SGA", "LA", "FTA", "CLA"}
    assert {w.wet for w in register.WETTEN if w.stelsel == "AU-TAS"} == {"SGA", "CLA", "LA", "ACLTA"}
    assert {w.wet for w in register.WETTEN if w.stelsel == "AU-NT"} == {"SGA", "LA", "CAFTA", "PILDA"}
    assert gegevensbronnen.van("https://legislation.nt.gov.au/en/Legislation/SALE-OF-GOODS-ACT-1972").stelsel == "AU-NT"
    assert gegevensbronnen.van("https://www.legislation.wa.gov.au/legislation/statutes.nsf/law_a726.html").stelsel == "AU-WA"
    assert gegevensbronnen.van("https://www.legislation.tas.gov.au/view/whole/html/inforce/current/act-1896-014").stelsel == "AU-TAS"
    assert gegevensbronnen.van("https://legislation.sa.gov.au/lz?path=/c/a/sale%20of%20goods%20act%201895").stelsel == "AU-SA"
    per = bronnen_wereld.per_code()
    for code in ("AU-SA", "AU-WA", "AU-TAS", "AU-NT"):
        assert bronnen_wereld.status(per[code]) == "importer"
    assert per["AU-ACT"].status == "geen_bron" and per["AU-ACT"].reden and per["AU-ACT"].bron


def _nt_paginas():
    voor = ["", "NORTHERN TERRITORY OF AUSTRALIA", "SALE OF GOODS ACT 1972", "As in force at 14 December 1999",
            "Table of provisions", "Part I Preliminary", "1 Short title ............... 1",
            "Division 1 Transfer of property as between seller and", "buyer",
            "21 Goods must be ascertained ........ 8",
            "35D Action for recovery of certain money paid under mistake after", "Limitation Amendment Act 1993 ........ 9",
            "ENDNOTES"]
    tekst = ["", "NORTHERN TERRITORY OF AUSTRALIA", "As in force at 14 December 1999", "SALE OF GOODS ACT 1972",
             "An Act relating to the Sale of Goods", "Part I Preliminary", "1 Short title",
             "This Act may be cited as the Sale of Goods Act", "1972."]
    vervolg = ["", "Part I Preliminary", "", "Sale of Goods Act 1972 2", "",
               "Division 1 Transfer of property as between seller and", "buyer", "21 Goods must be ascertained",
               " (1) Where there is a contract for the sale of unascertained goods, no", "property passes.",
               "35D Action for recovery of certain money paid under mistake after", "Limitation Amendment Act 1993",
               " (1) Where money is paid under a mistake, an action is not maintainable",
               "12 months after the date of payment.", "Schedule", "Niet meer", "ENDNOTES"]
    return [voor, tekst, vervolg]


def test_nt_inhoudsopgave_koppen_en_delen(monkeypatch):
    monkeypatch.setattr(legnt, "pdf_regels", lambda data: _nt_paginas())
    g = legnt.parse(b"%PDF", "sale-of-goods-act-1972")
    assert (g.titel, g.versie, g.ruw_extensie) == ("Sale Of Goods Act 1972", "1999-12-14", "pdf")
    assert g.bron_url == "https://legislation.nt.gov.au/en/Legislation/SALE-OF-GOODS-ACT-1972"
    assert [a.nummer for a in g.artikelen] == ["1", "21", "35D"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].pad == "Part I Preliminary" and per["1"].tekst.endswith("Sale of Goods Act 1972.")
    assert per["21"].pad == "Part I Preliminary › Division 1 Transfer of property as between seller and buyer"
    assert per["35D"].opschrift.endswith("mistake after Limitation Amendment Act 1993")
    assert "12 months after the date of payment." in per["35D"].tekst and "Niet meer" not in per["35D"].tekst
    with pytest.raises(ValueError):
        legnt._id("../x")
    monkeypatch.setattr(legnt, "pdf_regels", lambda data: [["niets"]])
    with pytest.raises(RuntimeError):
        legnt.parse(b"%PDF", "sale-of-goods-act-1972")
