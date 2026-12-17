"""UNIDROIT: verdragen en protocollen (HTML-parser, register en dekking)."""
from pathlib import Path

from synoptikon.db import session
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_unidroit_1995():
    from synoptikon.importers import unidroit

    g = unidroit.parse((FIX / "unidroit_1995.html").read_bytes(), "cultural-1995")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    a1 = g.artikelen[0]
    a3 = g.artikelen[2]
    assert "SCOPE OF APPLICATION" in a1.pad
    assert "RESTITUTION OF STOLEN CULTURAL OBJECTS" in a3.pad
    assert "The possessor of a cultural object which has been stolen shall return it." in a3.tekst
    assert g.stijl == "Art" and g.ruw_extensie == "html"
    assert all("THE STATES PARTIES" not in a.tekst and "Instruments" not in a.tekst for a in g.artikelen)


def test_unidroit_cape_town():
    from synoptikon.importers import unidroit

    g = unidroit.parse((FIX / "unidroit_ctc.html").read_bytes(), "cape-town")
    a1, a2 = g.artikelen[:2]
    assert (a1.nummer, a1.opschrift) == ("1", "Definitions")
    assert (a2.nummer, a2.opschrift) == ("2", "The international interest")


def test_unidroit_register_en_dekking():
    from synoptikon.importers import register

    assert sum(1 for w in register.WETTEN if w.stelsel == "UNIDROIT") == 12
    with session() as s:
        r = dekking.meet(s, "UNIDROIT")
        assert (r.methode, r.totaal) == ("register", 12)
