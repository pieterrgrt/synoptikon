"""Nieuwe stelsels uit de seed krijgen bij het starten een rij, bestaande rijen alleen de toelichting uit de seed."""
import sqlite3

from synoptikon import db as database
from synoptikon.config import settings
from synoptikon.seed import ontbrekende_stelsels
from synoptikon.seed.stelsels import STELSELS


def test_start_vult_ontbrekende_stelsels_aan(tmp_path, monkeypatch):
    """Een database van vóór een nieuw stelsel: de volgende start voegt alleen dat stelsel toe."""
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    from synoptikon.models import Base, InhoudVertaling, Stelsel
    from synoptikon.services.vertalen import sleutel

    eng = create_engine(f"sqlite:///{tmp_path}/oud.db")
    Base.metadata.create_all(eng)
    with Session(eng) as s:
        s.add(Stelsel(code="NL", naam="Eigen naam", taal="nl", volgorde=999, actief=False, toelichting="Verouderd"))
        s.commit()
        nieuw = ontbrekende_stelsels(s)
        s.commit()
        assert set(nieuw) == {r[0] for r in STELSELS} - {"NL"}
        nl = s.get(Stelsel, "NL")
        assert (nl.naam, nl.volgorde, nl.actief, nl.familie) == ("Eigen naam", 999, False, None)
        assert nl.toelichting == next(r[3] for r in STELSELS if r[0] == "NL")  # volgt wel de seed
        assert s.scalar(select(InhoudVertaling.tekst).where(InhoudVertaling.hash == sleutel(nl.toelichting), InhoudVertaling.taal == "en"))
        assert ontbrekende_stelsels(s) == []


def test_init_db_zet_rij_en_wereldvelden_terug():
    with sqlite3.connect(settings.db_path) as c:
        c.execute("DELETE FROM stelsel WHERE code = 'US-PA'")
    database.init_db()
    with sqlite3.connect(settings.db_path) as c:
        assert c.execute("SELECT soort, ouder FROM stelsel WHERE code = 'US-PA'").fetchone() == ("deelstaat", "US")


def test_elk_stelsel_in_het_register_staat_in_de_seed():
    """Zonder seedrij weigert de database elke wet van dat stelsel (FOREIGN KEY constraint failed, #286)."""
    from synoptikon.importers import register

    assert {w.stelsel for w in register.WETTEN} - {r[0] for r in STELSELS} == set()


def test_us_release_met_uitgezonderde_wet():
    from synoptikon.importers import uscode

    pad = "releasepoints/us/pl/119/162not155/xml_usc01@119-162not155.zip"
    assert uscode.release_versie(pad) == "Public Law 119-162not155"
    assert uscode.release_nieuwer(pad, "Public Law 119-154")
    assert not uscode.release_nieuwer(pad, "Public Law 119-162not155")
    assert not uscode.release_nieuwer(pad, "Public Law 119-162")
    assert uscode.release_nieuwer(pad.replace("not155", ""), "Public Law 119-162not155")
