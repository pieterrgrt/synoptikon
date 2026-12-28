"""India (#487): parser van de Zenodo-dataset met Central Acts, register, bron en citeerwijze."""
from __future__ import annotations

import json

import pytest

from synoptikon.importers import bronnen_wereld, india_acts, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

WET = {
    "Act Title": "THE TEST ACT, 1872", "Act ID": "ACT NO. 9 OF 1872",
    "Chapters": {
        "0": {"ID": "CHAPTER I", "Name": "PRELIMINARY", "Sections": {
            "Section 1.": {"heading": "Short title.", "paragraphs": {"0": "This Act may be called the Test Act."}},
            "Section 2A.": {"heading": "Definitions.", "paragraphs": {
                "0": "In this Act,",
                "1": {"text": "(a) a proposal is made when", "contains": {"0": "(i) one person signifies;", "1": {"text": "(ii) another consents.", "contains": {"0": "Illustrations"}}}},
                "2": "(b) a promise is an accepted proposal."}}}},
        "1": {"ID": "CHAPTER II", "Name": "FORMATION", "Subheadings": [
            {"Name": "Contract of Sale", "Sections": {"Section 4.": {"heading": "Sale.", "paragraphs": {"0": "A contract of sale."}}}}]},
        "2": {"ID": "", "Name": "", "Sections": {"Section 5.": {"heading": "", "paragraphs": {}}, "Schedule": {"heading": "x", "paragraphs": {"0": "x"}}}},
    },
    "Schedule": {"SCHEDULE": {"0": "Rep."}},
}


def _parse(d: dict = WET):
    return india_acts.parse(json.dumps(d).encode(), "A1872-9.json")


def test_hoofdstukken_tussenkoppen_en_geneste_leden():
    g = _parse()
    assert [a.nummer for a in g.artikelen] == ["1", "2A", "4", "5"]
    assert (g.titel, g.versie, g.bron_url, g.ruw_extensie) == ("THE TEST ACT, 1872", india_acts.VERSIE, india_acts.RECORD, "json")
    assert g.artikelen[0].pad == "CHAPTER I PRELIMINARY" and g.artikelen[0].opschrift == "Short title."
    assert g.artikelen[1].tekst == ("In this Act,\n\n(a) a proposal is made when\n\n(i) one person signifies;\n\n(ii) another consents.\n\n"
                                    "Illustrations\n\n(b) a promise is an accepted proposal.")
    assert g.artikelen[2].pad == "CHAPTER II FORMATION › Contract of Sale"
    assert (g.artikelen[3].tekst, g.artikelen[3].opschrift, g.artikelen[3].pad) == ("—", None, None)
    assert "CC BY 4.0" in g.voorbehoud


def test_secties_direct_onder_de_wet_en_lege_wet():
    g = _parse({"Act Title": "T", "Sections": {"Section 1.": {"heading": "H", "paragraphs": {"0": "Tekst."}}}})
    assert [(a.nummer, a.pad) for a in g.artikelen] == [("1", None)]
    with pytest.raises(ValueError):
        _parse({"Act Title": "T", "Chapters": {}})


def test_register_bron_en_citeren_in():
    wetten = [w for w in register.WETTEN if w.stelsel == "IN" and w.importer == "india_acts"]
    assert {w.id for w in wetten} == {"A1872-9.json", "193003.json", "A2013-18.json", "a2019-35.json", "A1908-05.json"}
    assert {w.importer for w in register.WETTEN if w.stelsel == "IN"} == {"india_acts", "india_pdf"}
    assert bronnen_wereld.status(bronnen_wereld.per_code()["IN"]) == "importer"
    bron = gegevensbronnen.van(india_acts.RECORD)
    assert bron is not None and bron.stelsel == "IN" and bron.hergebruik == "open" and bron.tweede
    assert [(r.stelsel, r.nummer) for r in herken("s 10 Contract Act 1872")] == [("IN", "10")]
    assert [(r.stelsel, r.nummer) for r in herken("s. 2A CPA 2019")] == [("IN", "2A")]
