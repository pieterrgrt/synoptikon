"""De cache van de voorpagina en `/stelsels`: een verlopen waarde komt meteen terug en wordt op de achtergrond ververst."""
import threading
import time

from synoptikon import db as database, verborgen
from synoptikon.config import settings
from synoptikon.services import tellingen, verversen

from test_verborgen import grieks  # noqa: F401


def _verlopen(cache):
    for staat in cache.values():
        staat["tijd"] = time.monotonic() - verversen.TIJD - 1


def test_verlopen_waarde_komt_direct_terug_en_ververst_een_keer():
    cache: dict = {}
    aantal = []
    klaar = threading.Event()
    los = threading.Event()

    def bereken(db):
        aantal.append(1)
        if len(aantal) > 1:
            klaar.set()
            los.wait(5)
        return len(aantal)

    with database.session() as s:
        assert verversen.vers(cache, s, bereken) == 1
        _verlopen(cache)
        # Drie bezoekers terwijl de verversing loopt: allemaal de oude waarde, en er start er precies één.
        assert [verversen.vers(cache, s, bereken) for _ in range(3)] == [1, 1, 1]
        assert klaar.wait(5)
        assert verversen.vers(cache, s, bereken) == 1 and len(aantal) == 2
        los.set()
        for _ in range(100):
            if not next(iter(cache.values()))["bezig"]:
                break
            time.sleep(0.02)
        assert verversen.vers(cache, s, bereken) == 2 and len(aantal) == 2


def test_verse_waarde_wordt_niet_ververst():
    cache: dict = {}
    n = []
    with database.session() as s:
        for _ in range(3):
            verversen.vers(cache, s, lambda db: n.append(1) or len(n))
    assert len(n) == 1


def test_mislukte_verversing_houdt_de_oude_waarde():
    cache: dict = {}
    with database.session() as s:
        assert verversen.vers(cache, s, lambda db: 7) == 7
        _verlopen(cache)

        def stuk(db):
            raise RuntimeError("stuk")
        assert verversen.vers(cache, s, stuk) == 7
        for _ in range(100):
            if not next(iter(cache.values()))["bezig"]:
                break
            time.sleep(0.02)
        assert verversen.vers(cache, s, stuk) == 7


def test_achtergrondthread_houdt_verborgen_stelsels_gescheiden(grieks):  # noqa: F811
    """De oude waarde en de verversing van de beheerder bereiken nooit een lezer, en andersom."""
    tellingen._cache.clear()
    with database.session() as s:
        assert "GR" in {r[1] for r in tellingen.per_wettekst(s)}
        with verborgen.als(settings.verborgen_stelsels):
            assert "GR" not in {r[1] for r in tellingen.per_wettekst(s)}
    _verlopen(tellingen._cache)
    with database.session() as s:
        oud_beheerder = tellingen.per_wettekst(s)
        with verborgen.als(settings.verborgen_stelsels):
            oud_lezer = tellingen.per_wettekst(s)
    for _ in range(200):
        if not any(st["bezig"] for st in tellingen._cache.values()):
            break
        time.sleep(0.02)
    with database.session() as s:
        assert "GR" in {r[1] for r in tellingen.per_wettekst(s)}
        with verborgen.als(settings.verborgen_stelsels):
            assert "GR" not in {r[1] for r in tellingen.per_wettekst(s)}
    assert oud_beheerder is not oud_lezer
    tellingen._cache.clear()
