"""SE: dekkingsmeting tegen de geldende lagar, balkar en grundlagar in de SFST (Riksdagens öppna data)."""
import json

from synoptikon.db import session
from synoptikon.importers import riksdagen
from synoptikon.services import dekking


def test_is_wet():
    assert riksdagen.is_wet("Lag (1915:218) om avtal och andra rättshandlingar på förmögenhetsrättens område", "1915:218")
    assert riksdagen.is_wet("Aktiebolagslag (2005:551)", "2005:551")
    assert riksdagen.is_wet("Brottsbalk (1962:700)", "1962:700")
    assert riksdagen.is_wet("Regeringsform (1974:152)", "1974:152")
    assert not riksdagen.is_wet("Förordning (2026:2144) om motståndskraft", "2026:2144")
    assert not riksdagen.is_wet("Lag (2026:1) om ändring i brottsbalken", "2026:1")
    assert not riksdagen.is_wet("Något om föreskrifter", "N2026:9")


def test_geldende_wetten_per_jaar():
    per_jaar = {
        1962: [
            {"dok_id": "sfs-1962-700", "titel": "Brottsbalk (1962:700)", "beteckning": "1962:700"},
            {"dok_id": "sfs-1962-701", "titel": "Förordning (1962:701) om något", "beteckning": "1962:701"},
        ],
        2026: [
            {"dok_id": "sfs-2026-1", "titel": "Lag (2026:1) om ändring i brottsbalken", "beteckning": "2026:1"},
            {"dok_id": "sfs-2026-9", "titel": "Föreskrift om något", "beteckning": "N2026:9"},
        ],
    }
    assert riksdagen.geldende_wetten(per_jaar) == {"sfs-1962-700"}


def test_dekking_se_tegen_register(monkeypatch):
    monkeypatch.setattr(riksdagen, "geldende_wetten", lambda: {"sfs-1915-218", "sfs-1962-700"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"sfs-1915-218"})
    with session() as s:
        r = dekking.meet(s, "SE")
        assert r.methode == "register"
        assert r.bron == "Riksdagens öppna data (SFST): geldende lagar, balkar en grundlagar"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["sfs-1962-700"]
        s.rollback()
