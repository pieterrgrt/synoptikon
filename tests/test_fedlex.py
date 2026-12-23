"""CH: Fedlex en de dekkingsmeting tegen de geldende Bundesgesetze."""
import json
from pathlib import Path

import pytest

from synoptikon.db import session
from synoptikon.importers import ImportOvergeslagen, bijwerken, fedlex
from synoptikon.models import Wettekst
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"


def test_geldende_bundesgesetze_uit_sparql_json():
    antwoord = json.loads((FIX / "fedlex_bundesgesetze.json").read_text())
    assert fedlex.geldende_bundesgesetze(lambda: antwoord) == {
        "eli/cc/24/233_245_233",
        "eli/cc/27/317_321_377",
        "eli/cc/1988/1776_1776_1776",
        "eli/cc/1999/404",
    }


def test_dekking_ch_tegen_register(monkeypatch):
    monkeypatch.setattr(fedlex, "geldende_bundesgesetze", lambda: {"eli/cc/24/233_245_233", "eli/cc/1999/404"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"eli/cc/24/233_245_233"})
    with session() as s:
        r = dekking.meet(s, "CH")
        assert r.methode == "register"
        assert r.bron == "Fedlex SR: geldende Bundesgesetze en de Bundesverfassung"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["eli/cc/1999/404"]
        s.rollback()


def test_zgb_telt_als_aanwezig_bij_wettekst(monkeypatch):
    monkeypatch.setattr(fedlex, "geldende_bundesgesetze", lambda: {"eli/cc/24/233_245_233"})
    with session() as s:
        s.add(Wettekst(wet_id="eli/cc/24/233_245_233", stelsel_code="CH", titel="ZGB", versie="2026-07-01",
                       grootte=6, bron_url="https://www.fedlex.admin.ch/eli/cc/24/233_245_233/de"))
        s.flush()
        r = dekking.meet(s, "CH")
        assert (r.totaal, r.aanwezig) == (1, 1)
        s.rollback()


def test_geen_verzoek_naar_filestore(monkeypatch):
    """robots.txt van fedlex.data.admin.ch sluit /filestore/* uit (#305): ophalen doet geen enkel verzoek."""
    def verboden(*a, **k):
        raise AssertionError("er gaat een verzoek naar Fedlex")

    monkeypatch.setattr(fedlex, "client", verboden)
    with pytest.raises(ImportOvergeslagen, match="#305"):
        fedlex.haal_op("cc/24/233_245_233")
    assert "CH" not in bijwerken.AANVULLEN_STELSELS
