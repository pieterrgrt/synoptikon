"""Tonga (#312): parser met fixture, register, bronregel en inventaris."""
import pytest

from synoptikon.importers import bronnen_wereld, pacleg, register
from synoptikon.services import gegevensbronnen

# per bladzijde (regel, beginpositie, lettergrootte)
BLADEN = [
    [("1 Short title.............. 5", 77, 11), ("2 Shares.............. 5", 77, 11), ("3 Repeal.............. 6", 77, 11)],
    [("Companies Act Section 1", 77, 10), ("2020 Revised Edition Page 5", 231, 10), ("to", 85, 22),
     ("PART I - PRELIMINARY", 200, 14), ("1 Short title", 77, 11), ("This Act may be cited as the", 105, 11),
     ("Companies Act.", 105, 11), ("2 Shares of the", 77, 11), ("company", 105, 11), ("(1) A company may issue shares under subsection", 105, 11),
     ("(2) of this Act.", 133, 11), ("161-171 Repealed", 77, 11),
     ("(Sec.9)", 300, 11), ("3 Repeal", 77, 11), ("SCHEDULE 1", 200, 14), ("4 Vervolg van de bijlage", 77, 11)],
]


def test_secties_paden_en_versie(monkeypatch):
    monkeypatch.setattr(pacleg, "_bladzijden", lambda data: BLADEN)
    g = pacleg.parse(b"%PDF", "TO-C-1995-0014", titel="Companies Act")
    assert (g.versie, g.ruw_extensie) == ("2020-01-01", "pdf")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("1", "Short title"), ("2", "Shares of the company"), ("3", "Repeal")]
    een, twee, drie = g.artikelen
    assert een.tekst == "This Act may be cited as the Companies Act." and een.pad == "PART I - PRELIMINARY"
    assert twee.tekst == "(1) A company may issue shares under subsection (2) of this Act."
    assert drie.tekst == "(repealed)"
    monkeypatch.setattr(pacleg, "_bladzijden", lambda data: [[("niets", 77, 11)]])
    with pytest.raises(RuntimeError):
        pacleg.parse(b"%PDF", "TO-C-1995-0014")


def test_id_en_huidige_pdf():
    basis = "/cms/images/LEGISLATION/PRINCIPAL/1995/1995-0014/CompaniesAct"
    lijst = f'<a href="{basis}_2.pdf">a</a><a href="{basis}_10.pdf">b</a>'
    assert pacleg.huidige_pdf(lijst, "TO-C-1995-0014") == f"https://ago.gov.to{basis}_10.pdf"
    with pytest.raises(ValueError):
        pacleg._id("TV-S-1991-0010")
    with pytest.raises(RuntimeError):
        pacleg.huidige_pdf("", "TO-C-1995-0014")


def test_register_bronnen_en_inventaris():
    assert {w.wet for w in register.WETTEN if w.stelsel == "TO"} == {"CONST", "CIVL", "CA"}
    url = "https://ago.gov.to/cms/images/LEGISLATION/PRINCIPAL/1995/1995-0014/CompaniesAct_3.pdf"
    assert gegevensbronnen.van(url).stelsel == "TO" and not gegevensbronnen.mag_importeren(url, commercieel=True)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["TO"]) == "importer"
    assert bronnen_wereld.per_code()["TV"].status == "geen_bron"
