"""FM: fsmlaw.org (#311), fixtures zonder netwerk."""
from pathlib import Path

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, fsmlaw, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


def test_hoofdstuk_zonder_inhoudsopgave_en_bronvermelding():
    g = fsmlaw.parse("title34", [("Chapter 1: General Provisions", (FIX / "fm_hoofdstuk_kort.html").read_bytes())])
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("101", "Short title"), ("102", "Definitions"),
                                                              ("103", "Unlawful acts or practices")]
    assert not any("Source:" in a.tekst or "Cross-reference" in a.tekst for a in g.artikelen)
    assert g.artikelen[0].pad == "Chapter 1: General Provisions"


def test_grondwet():
    g = fsmlaw.parse("constitution", [("", (FIX / "fm_grondwet_kort.html").read_bytes())])
    assert [a.nummer for a in g.artikelen] == ["1.1", "1.2", "1.3", "1.4", "2.1"]
    assert g.artikelen[-1].pad == "ARTICLE II Supremacy"


def test_index_zonder_vervallen_hoofdstukken():
    index = ('<a href="title32/T32_Ch01.htm">Chapter 1. Business Licensing (&sect;&sect; 101-110)</a>'
             '<a href="title32/T32_Ch05.htm">Chapter 5. Peddlers [REPEALED]</a>')
    assert fsmlaw.hoofdstukken(index, "title32") == [("title32/T32_Ch01.htm", "Chapter 1. Business Licensing")]


def test_register_en_stelsel():
    assert len([w for w in register.WETTEN if w.stelsel == "FM"]) == 6
    assert bronnen_wereld.status(bronnen_wereld.per_code()["FM"]) == "importer"
    assert gegevensbronnen.van(fsmlaw.BASIS + "x").stelsel == "FM"
    with database.session() as s:
        assert s.get(Stelsel, "FM") is not None
