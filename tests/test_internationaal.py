"""Internationaal recht 1 (#77): familie, zes stelsels, tabel Partij en bronneninventaris."""
import pytest
from sqlalchemy.exc import IntegrityError

from synoptikon import db as database
from synoptikon.models import Partij, Stelsel, Wettekst

CODES = ("UN", "RVE", "HCCH", "UNIDROIT", "UNCITRAL", "WTO")


def _wettekst(s, suffix: str) -> Wettekst:
    w = Wettekst(stelsel_code="EU", wet_id=f"TEST-PARTIJ-{suffix}", titel="Testverdrag", versie="2026-01-01")
    s.add(w)
    s.flush()
    return w


def test_zes_stelsels_internationaal():
    with database.session() as s:
        for code in CODES:
            st = s.get(Stelsel, code)
            assert st is not None, code
            assert (st.familie, st.soort) == ("internationaal", "internationaal"), code


def test_bestaand_stelsel_krijgt_lege_soort_gevuld():
    with database.session() as s:
        s.get(Stelsel, "NL").soort = None
    with database.session() as s:
        database._stelsel_wereld(s)
        assert s.get(Stelsel, "NL").soort == "staat"


def test_partij_verwijnt_met_wettekst():
    with database.session() as s:
        w = _wettekst(s, "cascade")
        p = Partij(wettekst_id=w.id, stelsel_code="NL")
        s.add(p)
        s.flush()
        wid, pid = w.id, p.id
        s.delete(w)
    with database.session() as s:
        assert s.get(Wettekst, wid) is None
        assert s.get(Partij, pid) is None


def test_partij_uniek_per_verdrag_en_staat():
    with database.session() as s:
        w = _wettekst(s, "dubbel")
        s.add_all([Partij(wettekst_id=w.id, stelsel_code="NL"), Partij(wettekst_id=w.id, stelsel_code="NL")])
        with pytest.raises(IntegrityError):
            s.flush()
        s.rollback()


def test_inventaris_hcch_is_internationaal():
    from synoptikon.importers import bronnen_wereld

    assert bronnen_wereld.per_code()["HCCH"].soort == "internationaal"
