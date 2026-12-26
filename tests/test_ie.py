"""IE: electronic Irish Statute Book (ELI-XML en de Constitution-pagina), Classified List en dekking."""
from pathlib import Path

import pytest

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld, irish_statute, irish_statute_register, register
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.services import artikelen, dekking, gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def consumenten():
    return irish_statute.parse(
        (FIX / "ie_consumenten.xml").read_bytes(),
        "2022/act/37",
        titel="Consumer Rights Act 2022",
    )


@pytest.fixture(scope="module")
def grondwet():
    return irish_statute.parse((FIX / "ie_grondwet.html").read_bytes(), "cons")


def test_consumenten_artikelen_koppen_en_metadata(consumenten):
    per = {a.nummer: a for a in consumenten.artikelen}
    assert list(per) == ["1", "2", "3"]  # de bijlage onder backmatter telt niet mee
    assert per["1"].opschrift == "Short title and commencement"
    assert per["1"].pad == "PART 1 · Preliminary and general"
    assert per["1"].tekst == ("(1) This Act may be cited as the Consumer Rights Act 2022.\n\n"
                              "(2) It comes into operation on such day as the Minister may appoint.")
    assert per["2"].opschrift == "Interpretation"
    assert per["2"].pad == "PART 1 · Preliminary and general › Chapter 1 · Interpretation"
    assert per["2"].tekst.startswith("(1) In this Part—")
    assert consumenten.titel == "Consumer Rights Act 2022"
    assert consumenten.versie == "oorspronkelijke tekst (2022-11-07)"
    assert consumenten.bron_url == "https://www.irishstatutebook.ie/eli/2022/act/37/enacted/en/html"
    assert consumenten.ruw_extensie == "xml"


def test_consumenten_quotes_voetnoot_tabel_en_crosshead(consumenten):
    per = {a.nummer: a for a in consumenten.artikelen}
    assert "“consumer” means a natural person" in per["2"].tekst
    assert "OJ L 136" not in per["2"].tekst
    assert per["2"].tekst.endswith("is a reference to that Directive.")
    assert per["3"].opschrift == "Damages"
    assert per["3"].pad == "PART 2 · Remedies › Actions of contract"
    assert "Court | Amount\n\nDistrict Court | €15,000" in per["3"].tekst
    assert per["3"].tekst.startswith("(1) A consumer may claim damages.")
    assert "Not part of the body" not in per["3"].tekst


def test_grondwet_artikelen_en_koppen(grondwet):
    assert [a.nummer for a in grondwet.artikelen] == ["1", "2", "40", "42A"]
    per = {a.nummer: a for a in grondwet.artikelen}
    assert per["1"].pad == "THE NATION"
    assert per["1"].tekst.startswith("The Irish nation hereby affirms")
    assert per["40"].pad == "FUNDAMENTAL RIGHTS › PERSONAL RIGHTS"
    assert per["40"].tekst.startswith("1 1° All citizens")
    assert len(per["40"].tekst.split("\n\n")) == 2
    assert per["42A"].pad == "FUNDAMENTAL RIGHTS › CHILDREN"
    assert "natural and imprescriptible rights" in per["42A"].tekst
    assert "Not an article" not in per["42A"].tekst
    assert grondwet.versie == "1937-07-01"
    assert grondwet.bron_url == "https://www.irishstatutebook.ie/eli/cons/en/html"
    assert grondwet.ruw_extensie == "html"


def test_haal_op_gebruikt_eli_xml_en_de_grondwetpagina(monkeypatch, consumenten, grondwet):
    gezien = []

    def haal(url):
        gezien.append(url)
        if url == irish_statute.CONS:
            return (FIX / "ie_grondwet.html").read_bytes()
        return (FIX / "ie_consumenten.xml").read_bytes()

    monkeypatch.setattr(irish_statute, "_haal", haal)
    g = irish_statute.haal_op("2022/act/37", titel="Consumer Rights Act 2022")
    w = irish_statute.haal_op("cons")
    assert gezien == [
        "https://www.irishstatutebook.ie/eli/2022/act/37/enacted/en/xml",
        "https://www.irishstatutebook.ie/eli/cons/en/html",
    ]
    assert len(g.artikelen) == len(consumenten.artikelen) == 3
    assert len(w.artikelen) == len(grondwet.artikelen) == 4


def test_register_ie_en_citeerregels():
    wetten = [w for w in register.WETTEN if w.stelsel == "IE"]
    assert len(wetten) == 10
    assert all(w.importer == "irish_statute" and w.systematiek for w in wetten)
    assert {w.id for w in wetten} == {
        "cons", "1980/act/16", "2022/act/37", "2007/act/19", "2014/act/38",
        "1961/act/41", "1957/act/6", "1961/act/39", "1991/act/8", "2000/act/27",
    }
    assert all(_wet_id(w) == w.id for w in wetten)
    assert {w.wet for w in wetten} <= set(artikelen.ANDERE_WETTEN["IE"])
    assert artikelen.citeer("IE", "15", "CRA 2022") == "s 15 CRA 2022"
    assert artikelen.citeer("IE", "40", "Constitution") == "Article 40 Constitution"
    assert [(r.stelsel, r.nummer, r.wet) for r in artikelen.herken("s 15 CRA 2022")] == [("IE", "15", "CRA 2022")]
    assert [(r.stelsel, r.nummer, r.wet) for r in artikelen.herken("Article 40 Constitution")] == [("IE", "40", "Constitution")]


def test_inventaris_bronvoorwaarden_en_stelsel():
    inv = bronnen_wereld.per_code()["IE"]
    assert bronnen_wereld.status(inv) == "importer"
    assert "irishstatutebook.ie" in inv.bron

    bron = gegevensbronnen.van("https://www.irishstatutebook.ie/eli/2022/act/37/enacted/en/html")
    assert bron.stelsel == "IE" and bron.geverifieerd and bron.hergebruik == "open"
    assert gegevensbronnen.mag_importeren(bron.licentie_url, commercieel=True)
    lijst = gegevensbronnen.van("https://revisedacts.lawreform.ie/classlist/6")
    assert lijst.stelsel == "IE" and lijst.hergebruik == "open"

    from synoptikon.seed import stelsels_europa

    ie = next(s for s in stelsels_europa.STELSELS if s[0] == "IE")
    assert ie[1] == "Ierland" and ie[5] == "common_law"


def test_geldende_acts_uit_classlist():
    html = (FIX / "ie_classlist.html").read_text(encoding="utf-8")
    assert irish_statute_register.geldende_acts(
        lambda nr: html if nr == 1 else "", rubrieken=2
    ) == {"1961/act/41", "2014/act/38", "1893/act/71"}


def test_dekking_ie_tegen_register(monkeypatch):
    monkeypatch.setattr(irish_statute_register, "geldende_acts", lambda: {"2022/act/37", "2014/act/38"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, stelsel: {"2022/act/37"})
    with session() as s:
        rij = dekking.meet(s, "IE")
        assert rij.methode == "register"
        assert "Classified List of In-Force Legislation" in rij.bron
        assert (rij.totaal, rij.aanwezig) == (2, 1)
        assert "2014/act/38" in rij.ontbrekend
        s.rollback()


def test_aan_te_vullen_nieuwste_eerst_en_vanaf_1922(monkeypatch):
    """Van Acts vóór 1922 heeft de eISB geen ELI-XML."""
    monkeypatch.setattr(irish_statute_register, "geldende_acts", lambda haal=None: {"1922/act/1", "2024/act/9", "2024/act/10", "1908/act/69"})
    assert irish_statute_register.aan_te_vullen() == ["2024/act/10", "2024/act/9", "1922/act/1"]
