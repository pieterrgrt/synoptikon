"""India (#504): de Grondwet en de DPDP Act 2023 uit pdf's; de parsers werken op regels per pagina, zonder netwerk."""
from __future__ import annotations

import pytest

from synoptikon.importers import bronnen_wereld, india_pdf, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

GRONDWET = [
    ["THE CONSTITUTION OF INDIA", "(Part III.—Fundamental Rights)", "7", "WE, THE PEOPLE OF INDIA, having solemnly resolved",
     "PART I", "THE UNION AND ITS TERRITORY",
     "1. Name and territory of the Union.—(1) India, that is Bharat,", "shall be a Union of States.",
     "[(2) The States and the territories thereof shall be as specified in", "the First Schedule.]",
     "2. Admission or establishment of new States.—Parliament may by", "law admit into the Union new States.",
     "2A. [Sikkim to be associated with the Union.] —Omitted by the", "Constitution (Thirty-sixth Amendment) Act, 1975.]",
     "PART III", "FUNDAMENTAL RIGHTS", "General",
     "12. Definition.—In this Part, the State includes", "the Government of India."],
    ["THE CONSTITUTION OF INDIA", "12", "Right to Equality",
     "14. Equality before law.—The State shall not deny to any person equality", "before the law.",
     "21. Protection of life and personal liberty.—No person shall be deprived of", "his life or personal liberty.",
     "21A. Right to education.—The State shall provide free", "and compulsory education.",
     "[22A. Persons not to be deprived of property save by authority of", "law.— No person shall be deprived of his property.]",
     "(a) een lid dat niet moet verdwijnen", "THE SCHEDULES", "FIRST SCHEDULE", "1. Name of the State."],
]


def test_grondwet_artikelen_kopjes_en_vervallen_artikelen():
    a = india_pdf._grondwet(GRONDWET)
    assert [x.nummer for x in a] == ["1", "2", "12", "14", "21", "21A", "22A"]
    een, twee, *_ = a
    assert een.opschrift == "Name and territory of the Union" and een.pad == "PART I THE UNION AND ITS TERRITORY"
    assert een.tekst == "(1) India, that is Bharat, shall be a Union of States.\n\n(2) The States and the territories thereof shall be as specified in the First Schedule."
    assert twee.tekst == "Parliament may by law admit into the Union new States."
    assert a[2].pad == "PART III FUNDAMENTAL RIGHTS"
    assert a[3].pad == "PART III FUNDAMENTAL RIGHTS › Right to Equality" and a[3].opschrift == "Equality before law"
    assert a[6].opschrift == "Persons not to be deprived of property save by authority of law"
    assert "Schedule" not in " ".join(x.tekst for x in a[4:]) and "Name of the State" not in a[-1].tekst  # de Schedules ontbreken


DPDP = [
    ["THE DIGITAL PERSONAL DATA PROTECTION ACT, 2023", "CHAPTER I", "PRELIMINARY",
     "1. (1) This Act may be called the Digital Personal Data Protection Act, 2023.", "(2) It shall come into force on a date.",
     "Short title and", "commencement.", "vlk/kkj.k", "EXTRAORDINARY"],
    ["2 THE GAZETTE OF INDIA EXTRAORDINARY [PART II—", "2. In this Act, unless the context otherwise requires,—",
     "(a) “Board” means the Data Protection Board of India", "established under section 18;", "24 of 1997.",
     "3. Subject to the provisions of this Act, it shall—", "(a) apply to digital personal data.",
     "Definitions.", "Application", "of Act."],
    ["SEC. 1] THE GAZETTE OF INDIA EXTRAORDINARY 3", "CHAPTER II", "OBLIGATIONS OF DATA FIDUCIARY",
     "4. (1) A person may process personal data only in accordance with this Act", "and for a lawful purpose,",
     "(2) a complaint may be made to the", "Board,", "Grounds for", "processing", "personal data."],
    ["THE GAZETTE OF INDIA EXTRAORDINARY", "(1) niet opnemen", "THE SCHEDULE"],
]


def test_dpdp_secties_hoofdstukken_en_kantlijnkopjes():
    a = india_pdf._dpdp(DPDP)
    assert [x.nummer for x in a] == ["1", "2", "3", "4"]
    assert [x.opschrift for x in a] == ["Short title and commencement.", "Definitions.", "Application of Act.", "Grounds for processing personal data."]
    assert [x.pad for x in a] == ["CHAPTER I PRELIMINARY"] * 3 + ["CHAPTER II OBLIGATIONS OF DATA FIDUCIARY"]
    assert a[1].tekst == "In this Act, unless the context otherwise requires,—\n\n(a) “Board” means the Data Protection Board of India established under section 18;"
    assert a[3].tekst.endswith("(2) a complaint may be made to the Board,")  # een kort slot van de tekst is geen kopje
    assert "24 of 1997" not in a[1].tekst and "niet opnemen" not in " ".join(x.tekst for x in a)


def test_parse_zonder_artikelen_geeft_een_fout(monkeypatch):
    monkeypatch.setattr(india_pdf.pdftekst, "regels", lambda data, **kw: [["leeg"]])
    with pytest.raises(ValueError):
        india_pdf.parse(b"", "in-dpdp")


def test_register_bron_en_citeren():
    wetten = {w.id: w for w in register.WETTEN if w.stelsel == "IN" and w.importer == "india_pdf"}
    assert set(wetten) == {"in-constitution", "in-dpdp"} and set(wetten) == set(india_pdf.BRONNEN)
    assert all(w.systematiek for w in wetten.values())
    assert bronnen_wereld.status(bronnen_wereld.per_code()["IN"]) == "importer"
    for _, _, url, _ in india_pdf.BRONNEN.values():
        bron = gegevensbronnen.van(url)
        assert bron is not None and bron.stelsel == "IN" and gegevensbronnen.mag_importeren(url)
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("art. 21 Constitution of India")] == [("IN", "21", "Constitution of India")]
    assert [(r.stelsel, r.nummer) for r in herken("s 5 DPDP Act 2023")] == [("IN", "5")]
