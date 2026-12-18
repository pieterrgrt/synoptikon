"""LT: Litouwse kernwetten uit de Teisės aktų registras via data.gov.lt (fixtures, geen netwerk)."""
import json
from pathlib import Path

import pytest
from sqlalchemy import delete

from synoptikon import db as database
from synoptikon.importers import lt, register, store
from synoptikon.models import Wettekst

FIX = Path(__file__).parent / "fixtures"


def test_parse_civilinis_kodeksas_artikelen_koppen_en_inleiding():
    g = lt.parse((FIX / "lt_civil_kort.txt").read_bytes(), "TAR.8A39C83848CB",
                 titel="Lietuvos Respublikos civilinis kodeksas",
                 bron_url="https://e-tar.lt/portal/lt/legalAct/TAR.8A39C83848CB/yxqSleVfwQ")
    assert g.titel == "Lietuvos Respublikos civilinis kodeksas"
    assert g.versie == "2026-12-09"
    assert g.ruw_extensie == "txt" and g.stijl == "Art"
    assert g.bron_url.endswith("/yxqSleVfwQ")
    assert [a.nummer for a in g.artikelen] == ["1.1", "1.2"]  # de goedkeuringswet ervoor valt weg
    a1 = g.artikelen[0]
    assert a1.opschrift == "Lietuvos Respublikos civilinio kodekso reglamentuojami santykiai"
    assert a1.pad == (
        "PIRMOJI KNYGA · BENDROSIOS NUOSTATOS › I DALIS · CIVILINIAI ĮSTATYMAI IR JŲ TAIKYMAS › "
        "I SKYRIUS · CIVILINIAI ĮSTATYMAI IR JŲ REGLAMENTUOJAMI SANTYKIAI"
    )
    assert a1.tekst.startswith("1. Lietuvos Respublikos civilinis kodeksas reglamentuoja")
    assert len(a1.tekst.split("\n\n")) >= 2
    assert "Straipsnio pakeitimai" not in a1.tekst and "Nr. XI" not in a1.tekst


def test_parse_konstitucija_zonder_opschrift_en_met_skirsnis():
    g = lt.parse((FIX / "lt_konst_kort.txt").read_text(encoding="utf-8"), "TAR.47BB952431DA",
                 titel="Lietuvos Respublikos Konstitucija")
    assert g.versie == "2022-05-22"
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    a1 = g.artikelen[0]
    assert a1.opschrift is None
    assert a1.pad == "I SKIRSNIS · LIETUVOS VALSTYBĖ"
    assert a1.tekst == "Lietuvos valstybė yra nepriklausoma demokratinė respublika."


def test_kies_versie_neemt_de_geldende_en_valt_terug_op_begonnen():
    rijen = [
        {"suvestines_id": "nieuw", "galioja_nuo": "2026-12-09T00:00:00", "galioja_iki": "2027-10-31T00:00:00"},
        {"suvestines_id": "oud", "galioja_nuo": "2026-09-27T00:00:00", "galioja_iki": "2026-12-08T00:00:00"},
        {"suvestines_id": "toekomst", "galioja_nuo": "2027-11-01T00:00:00", "galioja_iki": None},
    ]
    assert lt.kies_versie(rijen, "2026-12-18")["suvestines_id"] == "nieuw"
    assert lt.kies_versie(rijen, "2026-12-05")["suvestines_id"] == "oud"
    assert lt.kies_versie(rijen, "2027-12-01")["suvestines_id"] == "toekomst"
    assert lt.kies_versie(rijen, "2020-01-01") is None


def test_haal_op_kiest_de_actuele_suvestine(monkeypatch):
    gezien = []
    tekst = (FIX / "lt_konst_kort.txt").read_text(encoding="utf-8")

    def haal(url, *vragen):
        gezien.append((url, vragen))
        if url == lt.DOKUMENTAS:
            return [{"dokumento_id": "TAR.47BB952431DA", "pavadinimas": "Lietuvos Respublikos Konstitucija",
                     "nuoroda": "https://e-tar.lt/portal/lt/legalAct/TAR.47BB952431DA"}]
        if "suvestines_id=" in " ".join(vragen):
            return [{"tekstas_lt": tekst, "galioja_nuo": "2022-05-22T00:00:00", "galioja_iki": None,
                     "nuoroda": "https://e-tar.lt/portal/lt/legalAct/TAR.47BB952431DA/vkzKUoOclO"}]
        return [{"suvestines_id": "vkzKUoOclO", "galioja_nuo": "2022-05-22T00:00:00", "galioja_iki": None,
                 "nuoroda": "https://e-tar.lt/portal/lt/legalAct/TAR.47BB952431DA/vkzKUoOclO"}]

    monkeypatch.setattr(lt, "_haal", haal)
    g = lt.haal_op("TAR.47BB952431DA", titel="Grondwet", datum="2026-12-18")
    assert (g.wet_id, g.titel, g.versie) == ("TAR.47BB952431DA", "Grondwet", "2022-05-22")
    assert g.bron_url.endswith("vkzKUoOclO")
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    assert len(gezien) == 3 and all(u in (lt.DOKUMENTAS, lt.SUVESTINE) for u, _ in gezien)


def test_lokale_import_van_een_wet():
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "LT"))
        s.commit()
    g = lt.parse((FIX / "lt_konst_kort.txt").read_bytes(), "TAR.47BB952431DA", titel="Lietuvos Respublikos Konstitucija")
    with database.session() as s:
        w = store.sla_op(s, "LT", g, wet="Konstitucija")
        assert (w.stelsel_code, w.aantal, len(w.artikelen)) == ("LT", 2, 2)
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "LT"))
        s.commit()


def test_register_lt_heeft_vijf_kernwetten():
    lt_wetten = [w for w in register.WETTEN if w.stelsel == "LT"]
    assert len(lt_wetten) == 5
    assert all(w.importer == "lt" for w in lt_wetten)
    assert {w.id for w in lt_wetten} == {
        "TAR.8A39C83848CB", "TAR.47BB952431DA", "TAR.2E7C18F61454", "TAR.E22116F1B0E0", "TAR.D790096B17EE",
    }
    assert next(w for w in lt_wetten if w.wet is None).titel == "Lietuvos Respublikos civilinis kodeksas"


def test_geldende_wetten_filtert_wijzigingswetten_en_pagineert():
    from synoptikon.importers import lt_register

    paginas = {
        0: [
            {"dokumento_id": "TAR.8A39C83848CB", "pavadinimas": "Lietuvos Respublikos civilinis kodeksas"},
            {"dokumento_id": "W1", "pavadinimas": "Lietuvos Respublikos civilinio kodekso 1 straipsnio pakeitimo įstatymas"},
        ],
        2: [{"dokumento_id": "TAR.47BB952431DA", "pavadinimas": "Lietuvos Respublikos Konstitucija"}],
    }
    gezien = []

    def haal(offset):
        gezien.append(offset)
        return paginas.get(offset, [])

    assert lt_register.geldende_wetten(haal, limit=2) == {"TAR.8A39C83848CB", "TAR.47BB952431DA"}
    assert gezien == [0, 2]


def test_dekking_lt_tegen_register(monkeypatch):
    from synoptikon.db import session
    from synoptikon.importers import lt_register
    from synoptikon.services import dekking

    monkeypatch.setattr(lt_register, "geldende_wetten", lambda: {"TAR.8A39C83848CB", "TAR.47BB952431DA"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"TAR.8A39C83848CB"})
    with session() as s:
        r = dekking.meet(s, "LT")
        assert r.methode == "register"
        assert r.bron == ("data.gov.lt (Teisės aktų registras): geldende Įstatymai en de Konstitucija, "
                          "zonder wijzigingswetten")
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["TAR.47BB952431DA"]
        s.rollback()


def test_litouwse_verwijzingen():
    from synoptikon.services.artikelen import herken

    def _herken(t):
        return [(r.stelsel, r.nummer, r.wet) for r in herken(t)]

    assert _herken("art. 6.263 CK") == [("LT", "6.263", None)]
    assert _herken("CK 6.263 str.") == [("LT", "6.263", None)]
    assert _herken("CPK 123 str.") == [("LT", "123", "CPK")]
    assert _herken("art. 3 ABĮ") == [("LT", "3", "ABĮ")]
    assert _herken("Konstitucijos 5 straipsnis") == [("LT", "5", "Konstitucija")]
