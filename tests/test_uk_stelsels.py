"""Schotland en Noord-Ierland (#286): stelselrij, citeerregels en opslag van de kernwetten uit het register."""
import pytest

from synoptikon.importers import Artikel, Geparseerd, register, store
from synoptikon.services import artikelen

WETTEN = [w for w in register.WETTEN if w.stelsel in ("SC", "GB-NIR")]


def test_kernwetten_passen_in_een_lege_database_na_het_seeden(tmp_path):
    """Met foreign keys aan, zoals live: zonder stelselrij gaf dit `FOREIGN KEY constraint failed`."""
    from sqlalchemy import create_engine, event, func, select
    from sqlalchemy.orm import Session

    from synoptikon.models import Base, Stelsel, Wettekst
    from synoptikon.seed import ontbrekende_stelsels

    eng = create_engine(f"sqlite:///{tmp_path}/leeg.db")
    event.listen(eng, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(eng)
    with Session(eng) as s:
        ontbrekende_stelsels(s)
        for w in WETTEN:
            store.sla_op(s, w.stelsel, Geparseerd(wet_id=w.id, titel=w.titel, versie="2026-12-22", bron_url="https://www.legislation.gov.uk/" + w.id,
                                                  artikelen=[Artikel(nummer="1", tekst="Tekst.")], ruw=b"<x/>", ruw_extensie="xml"), w.wet)
        s.commit()
        per = dict(s.execute(select(Wettekst.stelsel_code, func.count()).group_by(Wettekst.stelsel_code)).all())
        assert per == {"SC": 5, "GB-NIR": 5}
        assert [(x.familie, x.soort) for x in (s.get(Stelsel, "SC"), s.get(Stelsel, "GB-NIR"))] == [("gemengd", "deelstaat"), ("common_law", "deelstaat")]


@pytest.mark.parametrize("w", WETTEN, ids=lambda w: w.wet)
def test_citeerregels(w):
    assert artikelen.wetnaam(w.stelsel, w.wet) == w.titel
    citaat = artikelen.citeer(w.stelsel, "12A", w.wet)
    assert citaat == f"{'s' if w.stelsel == 'SC' else 'art.'} 12A {w.wet}"
    soort = "section" if w.stelsel == "SC" else "article"
    for tekst in (citaat, f"{soort} 12A {w.titel}"):
        assert [(r.stelsel, r.nummer, r.wet) for r in artikelen.herken(tekst)] == [(w.stelsel, "12A", w.wet)], tekst


def test_schotland_staat_niet_als_seychellen_op_de_landenkaart():
    from synoptikon.services import wereldkaart

    paden = wereldkaart.paden()
    assert "SC" not in paden and "GB-NIR" not in paden
    assert "GB" in paden
