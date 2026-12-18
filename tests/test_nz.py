"""NZ: de PCO-XML van legislation.govt.nz, het register en de dekking."""
import json
from pathlib import Path

from synoptikon.db import session
from synoptikon.importers import (
    bronnen_wereld,
    legislation_nz,
    legislation_nz_register,
    register,
)
from synoptikon.services import artikelen, dekking, gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


def _refs(t: str) -> list[tuple]:
    return [(r.stelsel, r.wet, r.nummer) for r in artikelen.herken(t)]


def test_parse_act_met_koppen_als_pad_en_subsecties():
    g = legislation_nz.parse((FIX / "legislation_nz_act.xml").read_bytes(), "act_public_2017_5")
    assert g.titel == "Contract and Commercial Law Act 2017"
    assert g.versie == "2023-07-01"
    assert g.bron_url == "https://www.legislation.govt.nz/act/public/2017/5/en/latest/"
    assert g.ruw_extensie == "xml"
    per = {a.nummer: a for a in g.artikelen}
    assert list(per) == ["1", "2", "2A", "3A", "4"]
    assert "9" not in per  # bijlagen vallen weg
    assert per["1"].opschrift == "Title"
    assert per["1"].pad is None
    assert per["1"].tekst == "(1) This Act is the Contract and Commercial Law Act 2017."
    assert per["2"].opschrift == "Interpretation"
    assert per["2"].pad == "Part 1 Preliminary provisions › Interpretation"
    assert per["2"].tekst.startswith("(1) In this Act, unless the context otherwise requires,—")
    assert "(contract) means an agreement that is enforceable." in per["2"].tekst
    assert "(2) See section 3A of the Act." in per["2"].tekst
    assert "    (a) first thing; and" in per["2"].tekst
    assert "    (b) second thing." in per["2"].tekst
    assert "History note" not in per["2"].tekst and "History note" not in per["2A"].tekst
    assert per["2A"].tekst == "(repealed)"
    assert per["3A"].pad == "Part 1 Preliminary provisions › Interpretation"
    assert per["3A"].tekst == "Text of 3A."
    assert per["4"].pad == "Part 2 Contracts › Subpart 1 Formation"
    assert per["4"].tekst == "Plain paragraph."
    assert "Schedule text" not in "".join(a.tekst for a in g.artikelen)


def test_haal_op_gebruikt_de_xml_url(monkeypatch):
    gezien = []

    def haal(url):
        gezien.append(url)
        return (FIX / "legislation_nz_act.xml").read_bytes()

    monkeypatch.setattr(legislation_nz, "_haal", haal)
    g = legislation_nz.haal_op("act_public_2017_5", titel="CCLA 2017")
    assert gezien == ["https://www.legislation.govt.nz/act/public/2017/5/en/latest.xml"]
    assert g.titel == "CCLA 2017" and len(g.artikelen) == 5
    gezien.clear()
    legislation_nz.haal_op("act/public/2017/5")
    assert gezien == ["https://www.legislation.govt.nz/act/public/2017/5/en/latest.xml"]


def test_register_bevat_de_nz_kernwetten():
    wetten = [w for w in register.WETTEN if w.stelsel == "NZ"]
    assert len(wetten) == 15
    assert all(w.importer == "legislation_nz" and w.systematiek for w in wetten)
    per_id = {w.id: w for w in wetten}
    assert per_id["act_public_2017_5"].titel == "Contract and Commercial Law Act 2017"
    assert per_id["act_public_1993_105"].wet == "Companies Act 1993"
    assert per_id["act_public_1993_91"].wet == "CGA 1993"
    assert per_id["act_public_2007_91"].wet == "PLA 2007"
    assert per_id["act_public_1986_121"].wet == "FTA 1986"
    assert per_id["act_public_2016_48"].titel == "Senior Courts Act 2016"
    assert "act_public_2017_44" in per_id


def test_nieuw_zeelandse_verwijzingen():
    assert _refs("s 35 CCLA 2017") == [("NZ", "CCLA 2017", "35")]
    assert _refs("s 6 Consumer Guarantees Act 1993") == [("NZ", "CGA 1993", "6")]
    assert _refs("s 10 Senior Courts Act 2016") == [("NZ", "Senior Courts Act 2016", "10")]
    assert _refs("s 7 Trans-Tasman Proceedings Act 2010") == [("NZ", "Trans-Tasman Proceedings Act 2010", "7")]


def test_geldende_acts_pagineert_en_filtert():
    pagina_s = {
        1: json.loads((FIX / "legislation_nz_works_p1.json").read_text()),
        2: json.loads((FIX / "legislation_nz_works_p2.json").read_text()),
    }
    gezien = []

    def haal(page):
        gezien.append(page)
        return pagina_s[page]

    assert legislation_nz_register.geldende_acts(haal, per_page=2) == {
        "act_public_2017_5",
        "act_public_1993_105",
    }
    assert gezien == [1, 2]


def test_geldende_acts_zonder_sleutel_slaat_over(monkeypatch):
    import pytest

    from synoptikon.importers import ImportOvergeslagen

    monkeypatch.delenv("SYNOPTIKON_NZ_API_KEY", raising=False)
    monkeypatch.delenv("NZ_LEGISLATION_API_KEY", raising=False)
    with pytest.raises(ImportOvergeslagen):
        legislation_nz_register.geldende_acts()


def test_inventaris_en_bronvoorwaarden():
    inv = bronnen_wereld.per_code()["NZ"]
    assert bronnen_wereld.status(inv) == "importer"
    assert "legislation.govt.nz" in inv.bron

    bron = gegevensbronnen.van("https://www.legislation.govt.nz/act/public/2017/5/en/latest/")
    assert bron.stelsel == "NZ" and bron.hergebruik == "open" and bron.geverifieerd
    assert gegevensbronnen.mag_importeren("https://www.legislation.govt.nz/act/public/2017/5/en/latest/")


def test_dekking_nz_tegen_het_register(monkeypatch):
    monkeypatch.setattr(
        legislation_nz_register,
        "geldende_acts",
        lambda: {"act_public_2017_5", "act_public_1993_105"},
    )
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"act_public_2017_5"})
    with session() as s:
        r = dekking.meet(s, "NZ")
        assert r.methode == "register"
        assert "New Zealand Legislation API" in r.bron
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["act_public_1993_105"]
        s.rollback()
