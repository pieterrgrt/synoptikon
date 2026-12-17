"""BWBV-verdragen: `bwb.parse_verdrag` en `bulk.nl_verdragen` (elke taalversie als eigen Wettekst)."""
from pathlib import Path

from synoptikon.importers import bwb

FIX = Path(__file__).parent / "fixtures"
URL = "https://repository.officiele-overheidspublicaties.nl/bwb/BWBV0001000/2021-08-01_0/xml/BWBV0001000_2021-08-01_0.xml"


def test_parse_verdrag():
    versies = bwb.parse_verdrag((FIX / "bwbv_evrm.xml").read_bytes(), "BWBV0001000", URL)
    assert [(taal, soort) for taal, soort, _ in versies] == [("en", "authentiek"), ("nl", "vertaling")]
    per_taal = {taal: g for taal, _, g in versies}
    for g in per_taal.values():
        assert g.wet_id == "BWBV0001000"
        assert g.titel == "Verdrag tot bescherming van de rechten van de mens en de fundamentele vrijheden"
        assert g.versie == "2021-08-01"
        assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    en = {a.nummer: a for a in per_taal["en"].artikelen}
    nl = {a.nummer: a for a in per_taal["nl"].artikelen}
    assert "torture" in en["3"].tekst
    assert "foltering" in nl["3"].tekst
    assert en["1"].tekst.startswith("The High Contracting Parties")
    assert nl["1"].tekst.startswith("De Hoge Verdragsluitende Partijen")


def test_parse_verdrag_zonder_verdrag_elementen():
    xml = (FIX / "bwb_boek3.xml").read_bytes()
    versies = bwb.parse_verdrag(xml, "BWBR0005291")
    assert len(versies) == 1
    taal, soort, g = versies[0]
    assert (taal, soort) == ("nl", "authentiek")
    assert g.titel == "Burgerlijk Wetboek Boek 3"
    assert [a.nummer for a in g.artikelen] == ["3:84", "3:85", "3:90"]
