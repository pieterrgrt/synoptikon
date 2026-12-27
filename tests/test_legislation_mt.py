"""MT: Legislation Malta, ELI-pdf en sitemap, zonder netwerk in de tests."""
import json
from pathlib import Path

import pytest

from synoptikon.db import session
from synoptikon.importers import ImportOvergeslagen, bronnen_wereld, legislation_mt, register
from synoptikon.services import artikelen, dekking, gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


def _regels():
    return json.loads((FIX / "mt_cap16_regels.json").read_text(encoding="utf-8"))


def _parse(monkeypatch):
    monkeypatch.setattr(legislation_mt.pdftekst, "regels", lambda data: _regels())
    return legislation_mt.parse(b"pdf", "cap/16", titel="Civil Code", versie="2026-10-01")


def test_civil_code_artikelen_opschriften_en_pad(monkeypatch):
    g = _parse(monkeypatch)
    per = {a.nummer: a for a in g.artikelen}
    assert list(per) == [
        "1", "1A", "1B", "2", "3", "3A", "3B", "4", "4A", "5", "6", "6A",
        "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "21A", "22", "23",
    ]
    assert g.titel == "Civil Code" and g.versie == "2026-10-01"
    assert g.ruw_extensie == "pdf" and g.stijl == "Art"
    assert per["1"].opschrift == "Title" and per["1"].pad is None
    assert per["1A"].opschrift == "Persons"
    assert per["1A"].pad == "BOOK FIRST · OF PERSONS › PRELIMINARY"
    assert per["1B"].opschrift == "Extension of applicability to exclusive economic zone area or environment protection area"
    assert per["2"].opschrift == "Reciprocal duties of spouses"
    assert per["2"].pad.endswith("Title I · OF THE RIGHTS AND DUTIES ARISING FROM MARRIAGE › Sub-title 1 · OF THE MUTUAL  RIGHTS AND DUTIES OF SPOUSES")
    assert per["3"].opschrift == "Duty to contribute towards needs of the family"
    assert per["4"].opschrift == "Surname to be used by spouse and children of the family"
    assert per["4A"].opschrift == "Transitory provisions in respect of article 4"
    assert per["8"].opschrift == "Duties of children towards parents"


def test_civil_code_staart_en_publicatiegegevens_blijven_uit_tekst(monkeypatch):
    per = {a.nummer: a for a in _parse(monkeypatch).artikelen}
    assert "Duty to contribute" not in per["2"].tekst
    assert "Matrimonial home" not in per["3"].tekst
    assert "Duty of spouse towards children" not in per["3A"].tekst
    assert "Surname to be used" not in per["3B"].tekst
    assert "Duties of children" not in per["7"].tekst
    assert all("Added by:" not in a.tekst and "Substituted by:" not in a.tekst for a in per.values())
    assert all("Amended by:" not in a.tekst for a in per.values())
    assert "2020" not in per  # publicatiejaartal in de marge, geen vals artikel
    assert per["1A"].tekst.startswith("(1) Persons may either be natural persons")
    assert "\n\n(2) When used in any law" in per["1A"].tekst


def test_schedule_valt_weg(monkeypatch):
    monkeypatch.setattr(legislation_mt.pdftekst, "regels", lambda data: [[
        "Title.1. This is the Code.",
        "BOOK FIRST", "OF PERSONS",
        "Persons.", "Added by:", "VII.2026. 10.",
        "1A. A person has rights.",
        "FIRST SCHEDULE", "2. Geen nieuw hoofdartikel.",
    ]])
    g = legislation_mt.parse(b"pdf", "cap/16")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("1", "Title"), ("1A", "Persons")]


def _artikelen(monkeypatch, regels):
    monkeypatch.setattr(legislation_mt.pdftekst, "regels", lambda data: regels)
    return legislation_mt.parse(b"pdf", "cap/188").artikelen


def test_kopregel_van_elke_bladzijde_valt_weg(monkeypatch):
    a = _artikelen(monkeypatch, [["TATTOOING    [CAP. 188. 1", "Short title.1. This is the Act."],
                             ["2 CAP. 188.]    TATTOOING", "Offences.2. Nobody shall tattoo."]])
    assert [(x.nummer, x.tekst) for x in a] == [("1", "This is the Act."), ("2", "Nobody shall tattoo.")]


def test_kleine_l_voor_de_1_in_het_eerste_artikel(monkeypatch):
    a = _artikelen(monkeypatch, [["Short title.l. This is the Act.", "Offences.2. Nobody shall tattoo."]])
    assert [x.nummer for x in a] == ["1", "2"]


def test_verwijzing_naar_een_later_artikel_opent_geen_artikel(monkeypatch):
    a = _artikelen(monkeypatch, [["Title.1. This is the Act.", "It is subject to article", "9. of the Code.",
                              "Offences.2. Nobody shall tattoo.", "Fines.3. A fine is due."]])
    assert [x.nummer for x in a] == ["1", "2", "3"]


GRONDWET = [
    ["CONSTITUTION OF MALTA                                         1", "ARRANGEMENT OF ARTICLES",
     "CHAPTER I", "The Republic of Malta", "Article", "1. The Republic.", "2. Religion.",
     "CHAPTER II", "Principles", "3. Right to work.", "4. Hours of work."],
    ["Preambule met jaartallen.", "CHAPTER I", "Substituted by:", "LVIII.1974.2.", "The Republic of Malta",
     "The Republic", "and religion.", "1. (1) Malta is a republic.", "(2) Its territory is defined by law.",
     "Religion.", "2. The religion of Malta is Roman Catholic.",
     "2    CONSTITUTION OF MALTA", "CHAPTER II", "Principles", "Right to work.", "3. Every citizen has the right to work.",
     "Hours of work.", "Amended by:", "X.1977.2.", "4. Repealed by Act III of 2000.",
     "5. and 6. were renumbered by Act III of 2000.",
     "SCHEDULES TO THE CONSTITUTION", "7. Geen artikel."],
]


def test_grondwet_inhoudsopgave_en_paginakop_vallen_weg(monkeypatch):
    a = _artikelen(monkeypatch, GRONDWET)
    assert [x.nummer for x in a] == ["1", "2", "3", "4", "5"]
    per = {x.nummer: x for x in a}
    assert per["1"].tekst == "(1) Malta is a republic.\n\n(2) Its territory is defined by law."
    assert per["2"].tekst == "The religion of Malta is Roman Catholic."
    assert per["2"].opschrift == "Religion" and per["3"].opschrift == "Right to work"
    assert per["3"].pad == "CHAPTER II · Principles"
    assert "CONSTITUTION" not in " ".join(x.tekst for x in a)


def test_ingetrokken_artikel_houdt_zijn_tekst(monkeypatch):
    per = {x.nummer: x for x in _artikelen(monkeypatch, GRONDWET)}
    assert per["4"].tekst == "Repealed by Act III of 2000." and per["4"].opschrift == "Hours of work"
    assert per["5"].tekst == "and 6. were renumbered by Act III of 2000."


@pytest.mark.parametrize("titel", ["Tourist Guide Service Act  Repealed by Act XII of 1999", "Small Enterprises (Loan Guarantee) ActRepealed by Act II of 2015"])
def test_ingetrokken_wet_wordt_overgeslagen(monkeypatch, titel):
    monkeypatch.setattr(legislation_mt, "haal_op", lambda i: legislation_mt.Geparseerd(wet_id=i, titel=titel, versie="", artikelen=[], bron_url=""))
    with pytest.raises(ImportOvergeslagen, match="ingetrokken"):
        legislation_mt.haal_geldend("cap/397")


def test_portaalmetadata_en_haal_op(monkeypatch):
    portal = (FIX / "mt_cap16_portaal.html").read_text(encoding="utf-8")
    assert legislation_mt.metadata(portal, "cap/16") == ("Civil Code", "2026-10-01")
    gezien = []

    def haal(url):
        gezien.append(url)
        return portal.encode() if not url.endswith("/pdf") else b"pdf"

    monkeypatch.setattr(legislation_mt, "_haal", haal)
    monkeypatch.setattr(legislation_mt.pdftekst, "regels", lambda data: _regels())
    g = legislation_mt.haal_op("cap/16")
    assert (g.titel, g.versie) == ("Civil Code", "2026-10-01")
    assert gezien == ["https://legislation.mt/eli/cap/16/eng", "https://legislation.mt/eli/cap/16/eng/pdf"]
    assert g.bron_url == "https://legislation.mt/eli/cap/16/eng"


def test_sitemap_en_dekking(monkeypatch):
    ids = legislation_mt.geldende_wetten((FIX / "mt_sitemap.xml").read_bytes())
    assert ids == {"const", "cap/16", "cap/12"}
    monkeypatch.setattr(legislation_mt, "geldende_wetten", lambda: ids)
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"cap/16"})
    with session() as s:
        r = dekking.meet(s, "MT")
        assert r.methode == "register" and (r.totaal, r.aanwezig) == (3, 1)
        s.rollback()


def test_register_citaties_en_bron():
    wetten = [w for w in register.WETTEN if w.stelsel == "MT"]
    assert len(wetten) == 6 and all(w.importer == "legislation_mt" for w in wetten)
    assert {w.id for w in wetten} == {"const", "cap/16", "cap/13", "cap/386", "cap/378", "cap/12"}
    assert (artikelen.lees("MT", "art. 1031 CC").nummer, artikelen.lees("MT", "art. 1031 CC").wet) == ("1031", None)
    assert artikelen.lees("MT", "article 4 CA").wet == "CA"
    assert artikelen.lees("MT", "art. 66A COCP").nummer == "66A"
    assert bronnen_wereld.status(bronnen_wereld.per_code()["MT"]) == "importer"
    bron = gegevensbronnen.van("https://legislation.mt/eli/cap/16/eng")
    assert bron.stelsel == "MT" and bron.hergebruik == "onbekend"
