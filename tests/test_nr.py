"""NR: Laws of Naoero-importer (kleine fixture, geen netwerk), registerregels en citeerregels (#317)."""
from pathlib import Path

from synoptikon.importers import bronnen_wereld, register, ronlaw
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_artikelen_zonder_inhoudsopgave_en_drukkersresten():
    g = ronlaw.parse((FIX / "ronlaw_kort.json").read_bytes(), "Constitution of Naoero 1968", titel="Constitution of Naoero 1968")
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    a, b = g.artikelen
    assert a.opschrift == "The Republic of Naoero" and a.tekst.startswith("Naoero is an independent Republic.")
    assert b.pad.startswith("PART I") and "\n\n(2) A law inconsistent" in b.tekst
    assert "Job:" not in b.tekst and "CONSTITUTION OF NAOERO 1968" not in b.tekst
    assert g.versie == "Laws of Naoero, service 6 (2/9/2026)"


def test_nieuwste_consolidatie_van_precies_deze_wet():
    hits = [{"_source": {"file_path": f"/docs/acts/{n}"}} for n in
            ("2017/Limitation Act 2017_serv2.pdf", "2017/Limitation Act 2017_serv6.pdf", "2020/Limitation Act 2017 (Amendment) Act.pdf")]
    assert ronlaw.kies(hits, "Limitation Act 2017")["_source"]["file_path"].endswith("2017_serv6.pdf")


def test_register_bron_inventaris_en_citeerregel():
    w = [w for w in register.WETTEN if w.stelsel == "NR"]
    assert len(w) == 7 and all(x.importer == "ronlaw" for x in w)
    assert any(b.stelsel == "NR" for b in gegevensbronnen.BRONNEN)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["NR"]) == "importer"
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("s. 8 BNRA")] == [("NR", "BNRA", "8")]


def test_kopregels_bijlagen_en_tweeregelig_opschrift():
    paginas = ["1 Appointment of receiver and\nmanager\nThe court may appoint.\ns 3LAWS OF THE REPUBLIC OF NAOERO\n2 Second\nText.\nSecond Schedule\n1 Citation\nWeg."]
    a = ronlaw.artikelen(paginas)
    assert [(x.nummer, x.opschrift) for x in a] == [("1", "Appointment of receiver and manager"), ("2", "Second")]
    assert a[0].tekst == "The court may appoint." and a[1].tekst == "Text."


def test_uitvoeringsregeling_achter_de_wet_telt_niet_mee():
    paginas = ["TABLE OF AMENDMENTS\nx", "1 Short title\nThis Act may be cited as the Act.", "Declaration for Goods\n2008", "TABLE OF AMENDMENTS\nx", "2 Retail price\nWeg."]
    assert [(x.nummer, x.tekst) for x in ronlaw.artikelen(paginas)] == [("1", "This Act may be cited as the Act.")]
