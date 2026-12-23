"""Marshalleilanden (#312): parser met fixture, register, bronregel en inventaris."""
import pytest

from synoptikon.importers import bronnen_wereld, register, rmiparliament
from synoptikon.services import gegevensbronnen

# (lettergrootte, regel): 11 = inhoudsopgave, 10 = lopende kopregel, 13 = section-kop
REGELS = [
    (11.0, "§1. This Constitution to be Supreme Law. ........ 1"),
    (12.0, "ARTICLE II - BILL OF RIGHTS"),
    (13.0, "§4. Due Process and Fair"), (13.0, "Trial."),
    (12.0, "(1) No person shall be deprived of life without due"), (12.0, "process of law."),
    (18.0, "Page10 r"),
    (12.0, "(2) Bail shall not be excessive, or “public”"),
    (12.0, "(3) Third."),
    (14.0, "DIVISION15 - RULES AND"), (14.0, "REGULATIONS"),
    (13.0, "§129.5 Power to Prescribe New Rules."),
    (12.0, "The Registrar may prescribe rules in accordance with paragraphs"),
    (12.0, "(2) of this Section, selected as follows:"),
    (10.0, "from Mili 1 Iroijlaplap"),
    (12.0, "(3) The list is final."),
    (12.0, "NOTE 1:"),
    (12.0, "Referendum notes."),
]


def test_secties_koppen_en_paden(monkeypatch):
    monkeypatch.setattr(rmiparliament, "_regels", lambda data: REGELS)
    g = rmiparliament.parse(b"%PDF", "1979-0000", titel="Constitution")
    assert (g.titel, g.ruw_extensie) == ("Constitution", "pdf")
    een, twee = g.artikelen
    assert (een.nummer, een.opschrift, een.pad) == ("2.4", "Due Process and Fair Trial", "ARTICLE II — BILL OF RIGHTS")
    assert een.tekst == "(1) No person shall be deprived of life without due process of law.\n\n(2) Bail shall not be excessive, or “public”\n\n(3) Third."
    assert twee.tekst == ("The Registrar may prescribe rules in accordance with paragraphs (2) of this Section, selected as follows:"
                          "\n\nfrom Mili 1 Iroijlaplap\n\n(3) The list is final.")
    assert twee.nummer == "2.129.5" and twee.pad.endswith("DIVISION 15 — RULES AND REGULATIONS")
    monkeypatch.setattr(rmiparliament, "_regels", lambda data: [(12.0, "niets")])
    with pytest.raises(RuntimeError):
        rmiparliament.parse(b"%PDF", "1979-0000")


def test_id_en_huidige_pdf():
    basis = "/cms/images/LEGISLATION/PRINCIPAL/1990/1990-0091/1990-0091"
    lijst = f'<a href="{basis}_2.pdf">a</a><a href="{basis}_10.pdf">b</a><a href="{basis}_9.pdf">c</a>'
    assert rmiparliament.huidige_pdf(lijst, "1990-0091").endswith("_10.pdf")
    with pytest.raises(ValueError):
        rmiparliament._id("../x")
    with pytest.raises(RuntimeError):
        rmiparliament.huidige_pdf("", "1990-0091")


def test_register_bronnen_en_inventaris():
    assert {w.wet for w in register.WETTEN if w.stelsel == "MH"} == {"CONST", "BCA", "CPA", "CPROC"}
    url = "https://rmiparliament.org/cms/images/LEGISLATION/PRINCIPAL/1970/1970-0032/1970-0032_1.pdf"
    assert gegevensbronnen.van(url).stelsel == "MH" and not gegevensbronnen.mag_importeren(url, commercieel=True)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["MH"]) == "importer"
