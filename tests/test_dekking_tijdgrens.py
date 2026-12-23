"""De dekkingsmeting blijft niet hangen op één bron en zegt in het log waar ze is (services/dekking.py: meet_alles)."""
import fcntl
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from synoptikon.config import settings
from synoptikon.db import engine, session
from synoptikon.importers import http, legislation_uk_register
from synoptikon.models import Dekking
from synoptikon.services import dekking
from synoptikon.services.dekking import Meting


def _goed(db):
    return Meting("register", "test", {"a", "b"})


def _hangt(db):
    while True:
        try:
            time.sleep(60)
        except Exception:  # een importer die alles opvangt, mag de tijdgrens niet tegenhouden
            pass


def _meet(*codes):
    regels = []
    with session() as s:
        rijen = dekking.meet_alles(s, list(codes), regels.append)
    return {getattr(r, "stelsel_code", None) or r.sleutel: r for r in rijen}, regels


def test_hangende_bron_wordt_afgebroken_en_de_rest_gaat_door(monkeypatch):
    monkeypatch.setattr(settings, "dekking_minuten", 0.5 / 60)
    monkeypatch.setitem(dekking.REGISTERS, "CH", _hangt)
    monkeypatch.setitem(dekking.REGISTERS, "AT", _goed)
    with session() as s:
        s.merge(Dekking(stelsel_code="CH", methode="register", totaal=10, aanwezig=9))
    begin = time.monotonic()
    rijen, regels = _meet("CH", "AT")
    assert time.monotonic() - begin < 20
    assert "tijdgrens" in rijen["CH"].fout and (rijen["CH"].totaal, rijen["CH"].aanwezig) == (10, 9)
    assert rijen["AT"].fout is None and rijen["AT"].totaal == 2
    assert regels[0] == "dekking: start, 2 metingen"
    assert regels[1].startswith("CH: begin (grens")
    assert "fout: tijdgrens" in regels[2]
    assert regels[3].startswith("AT: begin") and regels[4].startswith("AT: 0/2 (register) in ")
    assert regels[5].startswith("dekking: klaar, 2 metingen") and regels[5].endswith("1 met fout")


def test_fout_en_crash_in_het_proces_van_een_bron(monkeypatch):
    class Lastig(Exception):  # zoals httpx.HTTPStatusError: niet te picklen
        def __init__(self, a, *, b):
            super().__init__(a)

    def kapot(db):
        raise Lastig("bron weg", b=1)

    monkeypatch.setitem(dekking.REGISTERS, "CH", kapot)
    monkeypatch.setitem(dekking.REGISTERS, "AT", lambda db: os._exit(9))
    rijen, _ = _meet("CH", "AT")
    assert rijen["CH"].fout == "Lastig: bron weg"
    assert "exitcode 9" in rijen["AT"].fout


def test_pauze_per_host_gaat_mee_naar_de_volgende_bron(monkeypatch):
    def bron(db):
        http._volgende["voorbeeld.test"] = 123.0
        return _goed(db)

    monkeypatch.setattr(http, "_volgende", {})
    monkeypatch.setitem(dekking.REGISTERS, "CH", bron)
    _meet("CH")
    assert http._volgende["voorbeeld.test"] == 123.0


def test_geen_databaseverbinding_open_tijdens_het_ophalen(monkeypatch):
    open_ = []

    def apart(stelsel):
        open_.append(engine().pool.checkedout() + engine().pool.checkedin())
        return _goed(None)

    monkeypatch.setattr(dekking, "_meting_apart", apart)
    _meet("CH", "AT")
    assert open_ == [0, 0]


def test_grens_laat_de_crawl_delay_van_legislation_gov_uk_toe():
    paginas = 17564 / legislation_uk_register.PER_PAGINA  # stand 23-12-2026
    assert dekking.tijdgrens("EN") > 1.25 * paginas * http.HOST_TUSSENTIJD["www.legislation.gov.uk"]
    assert dekking.tijdgrens("CH") == settings.dekking_minuten * 60


@pytest.fixture
def omgeving(tmp_path):
    """Een eigen datamap voor een echt `synoptikon dekking`-proces."""
    return {**os.environ, "SYNOPTIKON_DATA_DIR": str(tmp_path), "PYTHONUNBUFFERED": "1",
            "PYTHONPATH": str(Path(__file__).resolve().parents[1])}


def test_overslaan_als_er_een_bijwerkronde_loopt(omgeving, tmp_path):
    with open(tmp_path / ".bijwerken.lock", "w") as slot:
        fcntl.flock(slot, fcntl.LOCK_EX)
        r = subprocess.run([sys.executable, "-m", "synoptikon.cli", "dekking"], env=omgeving, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "overgeslagen" in r.stdout
    assert not (tmp_path / "synoptikon.db").exists()


def test_oud_slotbestand_houdt_de_meting_niet_tegen(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    assert not dekking.bijwerken_loopt()
    (tmp_path / ".bijwerken.lock").touch()  # blijft na elke ronde staan; alleen een vastgehouden slot telt
    assert not dekking.bijwerken_loopt()


def test_sigterm_stopt_meting_en_bron(omgeving):
    code = """
import os, sys, time
from synoptikon import cli
from synoptikon.services import dekking
def hangt(db):
    print("kind", os.getpid(), flush=True)
    time.sleep(120)
dekking.REGISTERS["CH"] = hangt
sys.argv = ["synoptikon", "dekking", "--stelsel", "CH"]
sys.exit(cli.main())
"""
    p = subprocess.Popen([sys.executable, "-c", code], env=omgeving, stdout=subprocess.PIPE, text=True)
    try:
        kind = next(int(r.split()[1]) for r in p.stdout if r.startswith("kind"))
        p.send_signal(signal.SIGTERM)
        rest = p.communicate(timeout=30)[0]
    finally:
        p.kill()
    assert p.returncode == 143 and "dekking: afgebroken bij CH" in rest
    with pytest.raises(ProcessLookupError):
        os.kill(kind, 0)
