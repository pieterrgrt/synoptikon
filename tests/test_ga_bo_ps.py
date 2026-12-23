"""GA, BO en PS (#311): fixtures zonder netwerk."""
from pathlib import Path

import pytest

from synoptikon import db as database
from synoptikon.importers import bronnen_wereld, jo_ga, lexivox, maqam, register
from synoptikon.models import Stelsel
from synoptikon.services import gegevensbronnen

FIX = Path(__file__).parent / "fixtures"


def test_gabon():
    g = jo_ga.parse((FIX / "ga_grondwet_kort.html").read_bytes(), "constitution")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    assert g.artikelen[0].pad == "TITRE PREMIER : DES PRINCIPES › CHAPITRE I : DU TEST"
    assert g.artikelen[2].pad == "TITRE II : SLOT" and g.artikelen[2].tekst == "Derde."


def test_bolivia():
    g = lexivox.parse((FIX / "bo_norm_kort.html").read_bytes(), "BO-COD-DL12760B")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [("1", "Objeto"), ("2", "Lista")]
    assert g.artikelen[1].tekst == "I. Uno.\n\nII. Dos."
    assert g.artikelen[0].pad == "Libro Primero › Título I" and g.versie == "1975-08-06"


def test_palestina():
    g = maqam.parse((FIX / "ps_wet_kort.html").read_bytes(), "11")
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    assert g.artikelen[0].tekst == "عنوان\n\nنص تجريبي."
    assert g.artikelen[0].pad == "الباب الاول أحكام عامة" and g.versie == "2003-01-01"
    # de wijzigingsmelding van Maqam is geen wettekst
    assert (g.artikelen[1].tekst, g.artikelen[1].opschrift, g.artikelen[0].opschrift) == ("نص ثان.", "معدلة", None)


@pytest.mark.parametrize("code,ids,url", [
    ("GA", set(jo_ga.PAGINAS), "https://journal-officiel.ga/x/"),
    ("BO", set(lexivox.NORMEN), lexivox.BASIS + "x"),
    ("PS", set(maqam.NORMEN), maqam.BASIS + "1/"),
])
def test_register_stelsel_en_bron(code, ids, url):
    assert {w.id for w in register.WETTEN if w.stelsel == code} == ids
    assert bronnen_wereld.status(bronnen_wereld.per_code()[code]) == "importer"
    assert gegevensbronnen.van(url).stelsel == code
    with database.session() as s:
        assert s.get(Stelsel, code) is not None
