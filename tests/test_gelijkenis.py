"""Gelijkenissen meten: corpus, toetsparen, zoekers en de beoordeling, zonder netwerk en zonder model.

Alles draait op een eigen kleine database met een nep-zoeker en een nep-Claude. Alleen de tests van de echte zoekers
vragen numpy (extra `gelijkenis`) en worden zonder overgeslagen."""
from __future__ import annotations

import csv
import json
import shutil
import sys
from collections import Counter
from dataclasses import replace
from datetime import datetime
from math import log, sqrt
from types import SimpleNamespace as NS

import anthropic
import httpx
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from synoptikon import cli
from synoptikon import db as database
from synoptikon.config import settings
from synoptikon.models import Base, Correspondentie, CorrespondentieArtikel, LlmGebruik, Stelsel, Wettekst, WettekstArtikel
from synoptikon.services import claude
from synoptikon.services import gelijkenis as g
from synoptikon.services.correspondentie import alle_correspondenties

MODEL = "claude-opus-5-5"


def _wet(stelsel, wet_id, versie, opgehaald, artikelen, **extra):
    return Wettekst(stelsel_code=stelsel, wet_id=wet_id, titel=wet_id, versie=versie, opgehaald=opgehaald, **extra,
                    artikelen=[WettekstArtikel(nummer=n, tekst=t, volgorde=i) for i, (n, t) in enumerate(artikelen)])


def _lid(stelsel, nummer, volgorde=0, **extra):
    return CorrespondentieArtikel(stelsel_code=stelsel, nummer=nummer, volgorde=volgorde, **extra)


def _nl(i):
    return f"Nederlandse bepaling nummer {i} over levering."


def _de(i):
    return f"Deutsche Vorschrift Nummer {i} über Übergabe."


@pytest.fixture(scope="module")
def voorbeeld_db(tmp_path_factory):
    """Een eigen database: 40 Nederlandse en 100 Duitse artikelen, en 30 thema's (3:i tegenover § i)."""
    pad = tmp_path_factory.mktemp("gelijkenis") / "synoptikon.db"
    motor = create_engine(f"sqlite:///{pad}")
    Base.metadata.create_all(motor)
    vroeg, laat = datetime(2026, 1, 1), datetime(2026, 2, 1)
    with Session(motor) as s:
        s.add_all(Stelsel(code=c, naam=c, taal=c.lower()) for c in ("NL", "DE", "FR"))
        s.flush()
        s.add_all([
            # De laatst opgehaalde versie heeft een ouder versielabel: `opgehaald` beslist, niet `versie`.
            _wet("DE", "bgb", "2026-09-01", vroeg, [("1", "Alte Fassung."), ("199", "Nur in der alten Fassung.")]),
            _wet("DE", "bgb", "2026-03-01", laat, [(str(i), _de(i)) for i in range(1, 101) if i != 41] + [("41", "(weggefallen)"), ("5a", _de("5a"))]),
            _wet("NL", "boek3", "1", vroeg, [(f"3:{i}", _nl(i)) for i in range(1, 41)] + [("3:41", "Vervallen")]),
            _wet("NL", "boek6", "1", vroeg, [("6:1", "Verbintenissen uit de wet.")]),
            _wet("DE", "hgb", "1", laat, [("377", "Rügeobliegenheit.")], wet="HGB"),
            _wet("DE", "los", "1", laat, [("500", "Bulkimport.")], kern=False),
        ])
        for i in range(1, 31):
            s.add(Correspondentie(titel=f"Thema {i:02}", artikelen=[_lid("NL", f"3:{i}"), _lid("DE", str(i), 1)]))
        s.commit()
    motor.dispose()
    return pad


@pytest.fixture
def datamap(voorbeeld_db, tmp_path, monkeypatch):
    shutil.copy(voorbeeld_db, tmp_path / "synoptikon.db")
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    return tmp_path


class NepZoeker(g.Zoeker):
    """Vindt een artikel aan het getal in de tekst: hoe dichterbij, hoe beter."""

    naam = map_naam = "nep"
    per_keer = 7

    def __init__(self):
        self.gezien = []

    def vectoren(self, teksten):
        self.gezien += teksten
        return [json.dumps(int("".join(c for c in t if c.isdigit()) or 0)).encode() for t in teksten]

    def scores(self, vragen, documenten):
        for v in vragen:
            yield [-abs(int(v) - int(d)) for d in documenten]


@pytest.fixture
def basis(datamap):
    with g.alleen_lezen(settings.db_path) as s:
        return NS(themas=alle_correspondenties(s), corpora={c: g.corpus(s, c) for c in ("NL", "DE")}, map=datamap)


@pytest.fixture
def meting(basis):
    return g.meet(g.Opslag(NepZoeker()), basis.corpora, basis.themas, "NL", "DE")


# --- corpus, toetsparen, verdeling ----------------------------------------------------------------------------------


def test_corpus_alleen_laatste_versie_van_de_hoofdcodificatie(basis):
    de = {a.nummer: a.tekst for a in basis.corpora["DE"]}
    assert de["1"] == _de(1) and "199" not in de  # niet de versie die eerder is opgehaald
    assert "377" not in de and "500" not in de  # geen andere wet, geen bulkimport
    assert "41" not in de and "3:41" not in {a.nummer for a in basis.corpora["NL"]}  # vervallen
    assert {"3:1", "6:1"} <= {a.nummer for a in basis.corpora["NL"]}  # meer wetten samen vormen de hoofdcodificatie


def test_database_is_alleen_lezen(datamap):
    with g.alleen_lezen(settings.db_path) as s:
        s.add(LlmGebruik(doel="x", model="x"))
        with pytest.raises(OperationalError, match="readonly"):
            s.flush()
        s.rollback()
    with pytest.raises(g.GelijkenisFout, match="Geen database"), g.alleen_lezen(datamap / "weg.db"):
        pass
    assert not (datamap / "weg.db").exists()


def test_toetsparen_schrijven_bereiken_uit(basis):
    c = Correspondentie(titel="Bereik", artikelen=[
        _lid("NL", None), _lid("NL", "1", wet="Fw"), _lid("NL", "3:10", tot="3:12"), _lid("NL", "3:2"),
        _lid("DE", "5", tot="7"), _lid("DE", "377", wet="HGB"), _lid("DE", None), _lid("DE", "20"), _lid("DE", "40", tot="41"),
    ])
    paren, zonder = g.toetsparen([c, Correspondentie(titel="Leeg", artikelen=[_lid("NL", "3:1"), _lid("DE", None)])], basis.corpora, "NL", "DE")
    assert zonder == ["Leeg"]
    assert paren[0].bron == "3:10" and paren[0].bronnen == ("3:10", "3:11", "3:12", "3:2")
    assert paren[0].doelen == {"5", "5a", "6", "7", "20", "40"}  # § 41 is vervallen, HGB is een eigen wet


def test_verdeling_ligt_vast():
    titels = [f"Thema {i}" for i in range(3000)]
    deel = [t for t in titels if g.is_insteldeel(t)]
    assert 0.30 < len(deel) / len(titels) < 0.37
    # Vastgelegd: verandert de hash, dan verhuizen thema's tussen instellen en rapporteren.
    assert [g.is_insteldeel(t) for t in titels[:12]] == VAST


VAST = [False, False, True, False, False, False, False, True, True, False, True, False]


# --- meten ----------------------------------------------------------------------------------------------------------


def test_rang_en_score(basis, meting):
    assert len(meting.uitslagen) == 30 and {u.rang for u in meting.uitslagen} <= {1, 2}
    c = Correspondentie(titel="Ver", artikelen=[_lid("NL", "3:1"), _lid("DE", "15"), _lid("DE", "12")])
    u = g.meet(g.Opslag(NepZoeker()), basis.corpora, [c], "NL", "DE").uitslagen[0]
    assert u.rang == 13 and u.top[12].nummer == "12"  # het best geplaatste goede antwoord telt; § 5a staat ervoor
    s = g.score([NS(rang=r) for r in (1, 2, 11, 40, 60)])
    assert s.top == {1: 0.2, 10: 0.4, 30: 0.6, 50: 0.8} and s.mediaan == 11 and s.aantal == 5
    assert g.score([]).mediaan is None


def test_opslag_rekent_ongewijzigde_artikelen_niet_opnieuw(tmp_path):
    een = NepZoeker()
    assert g.Opslag(een, tmp_path).haal(["art 1", "art 2", "art 1"]) == [b"1", b"2", b"1"]
    assert een.gezien == ["art 1", "art 2"]
    twee = NepZoeker()
    o = g.Opslag(twee, tmp_path)
    assert o.haal(["art 1", "art 3", "art 2"]) == [b"1", b"3", b"2"]
    assert twee.gezien == ["art 3"] and (o.berekend, o.gelezen) == (1, 2)


def test_rapport_met_eigen_themas(basis, meting):
    bestand = basis.map / "themas.txt"
    bestand.write_text("Thema 01\n\n Thema 07 \nThema 01\n", encoding="utf-8")
    eigen = g.lees_themas(bestand, [c.titel for c in basis.themas])
    assert eigen == {"Thema 01", "Thema 07"}
    regels = {r.split("  ")[1].strip(): r.split() for r in g.rapport(meting, eigen).splitlines() if r.startswith("  ")}
    eigen_rapport = [t for t in eigen if not g.is_insteldeel(t)]
    assert len(eigen_rapport) == 1 and regels["eigen thema's"][2] == "1"  # alleen het rapportdeel, net als bij Claude
    assert "1 paren horen bij het insteldeel en tellen niet mee" in g.rapport(meting, eigen)
    assert int(regels["rapporteren"][1]) + int(regels["instellen"][1]) == 30
    assert "eigen" not in g.rapport(meting)
    bestand.write_text("Thema 1\n", encoding="utf-8")
    with pytest.raises(g.GelijkenisFout, match="Onbekende thema's.*Thema 1"):
        g.lees_themas(bestand, [c.titel for c in basis.themas])


# --- de echte zoekers -----------------------------------------------------------------------------------------------


def test_letterreeksen_tegen_een_naieve_berekening():
    pytest.importorskip("numpy")
    docs = ["Die Übergabe der Sache an den Käufer.", "De levering van de zaak aan de koper.", "La délivrance de la chose.", "ab", "De koper, de koper!"]
    vraag = "delivrance de levering koper"

    def reeksen(t):
        t = g.Letterreeksen._normaal(t)
        return Counter(t[i:i + 4] for i in range(len(t) - 3))

    tellingen = [reeksen(d) for d in docs]
    n = len(docs)
    idf = {r: log((1 + n) / (1 + sum(r in t for t in tellingen))) + 1 for t in tellingen for r in t}
    verwacht = []
    for t in tellingen:
        w = {r: (1 + log(k)) * idf[r] for r, k in t.items()}
        verwacht.append(sum((1 + log(k)) * idf[r] * w[r] for r, k in reeksen(vraag).items() if r in w) / sqrt(sum(x * x for x in w.values())))
    z = g.Letterreeksen()
    assert list(z.scores(z.vectoren([vraag]), z.vectoren(docs)))[0] == pytest.approx(verwacht)
    assert g.Letterreeksen._normaal("Übergabe, é!") == " ubergabe e "


def test_bge_m3_laadt_het_model_pas_als_het_nodig_is(tmp_path, monkeypatch):
    np = pytest.importorskip("numpy")
    geladen, threads = [], []

    class Model:
        def __init__(self, naam, device):
            geladen.append(self)
            self.naam, self.max_seq_length = naam, 8192

        def encode(self, teksten, **_opties):
            return np.array([[len(t), 1.0] for t in teksten])

    monkeypatch.setitem(sys.modules, "torch", NS(set_num_threads=threads.append))
    monkeypatch.setitem(sys.modules, "sentence_transformers", NS(SentenceTransformer=Model))
    z = g.BgeM3()
    assert geladen == []
    v = g.Opslag(z, tmp_path).haal(["a", "bbb"])
    assert threads == [2] and [(m.naam, m.max_seq_length) for m in geladen] == [("BAAI/bge-m3", 512)]
    assert list(z.scores(v[:1], v)) == [[2.0, 4.0]]
    assert g.Opslag(g.BgeM3(), tmp_path).haal(["bbb"]) == v[1:] and len(geladen) == 1  # alles bewaard: geen model


# --- beoordelen -----------------------------------------------------------------------------------------------------


def _keuze(nummer, bron, doel, **extra):
    return {"nummer": nummer, "soort": "zelfde regel", "sterkte": "sterk", "reden": "r", "verschil": "v", "citaat_bron": bron, "citaat_doel": doel, **extra}


def test_citaat_moet_letterlijk_in_de_wettekst_staan(meting):
    u = next(u for u in meting.uitslagen if u.paar.thema == "Thema 10")
    bron = "Nederlandse bepaling nummer 10"
    o = g.controleer(u, {"kandidaten": [
        _keuze("10", bron, "Deutsche  Vorschrift\nNummer 10"),  # alleen de witruimte verschilt
        _keuze("9", bron, "Deutsche Vorschrift Nummer 10"),  # staat in een ander artikel
        _keuze("11", "De verkoper moet leveren", "Deutsche Vorschrift Nummer 11"),  # verzonnen
        _keuze("12", bron, "deutsche Vorschrift Nummer 12"),  # niet letterlijk
        _keuze("13", bron, ""),
        _keuze("10", bron, "Deutsche Vorschrift Nummer 10"),
        _keuze("4000", bron, "Deutsche Vorschrift"),
        _keuze("8", bron, "Deutsche Vorschrift Nummer 8", sterkte="matig"),
    ]})
    assert [k["nummer"] for k in o.keuzes] == ["10"] and len(o.geweigerd) == 7 and o.fout is None
    assert sum("niet letterlijk" in r for r in o.geweigerd) == 4
    zes = g.controleer(u, {"kandidaten": [_keuze(str(i), bron, f"Deutsche Vorschrift Nummer {i}") for i in range(8, 14)]})
    assert len(zes.keuzes) == 5 and "meer dan 5" in zes.geweigerd[0]
    leeg = g.controleer(u, {"kandidaten": []})
    assert leeg.fout is None and leeg.keuzes == leeg.geweigerd == []  # geen kandidaat is een antwoord
    assert g.controleer(u, ["x"]).fout


class NepBatches:
    """De Batch API: antwoordt per opdracht met `antwoord(params)`; telt wat er verstuurd wordt."""

    def __init__(self, antwoord):
        self.antwoord, self.verstuurd, self.gekeken = antwoord, [], 0
        self.messages = NS(batches=self)
        self.bij_versturen = lambda: None

    def with_options(self, max_retries):
        assert max_retries == 0
        return self

    def create(self, requests):
        self.bij_versturen()
        self.verstuurd.append(requests)
        return NS(id=f"batch_{len(self.verstuurd)}")

    def retrieve(self, _id):
        self.gekeken += 1
        return NS(processing_status="ended" if self.gekeken > 1 else "in_progress")

    def results(self, id_):
        for r in reversed(self.verstuurd[int(id_.split("_")[1]) - 1]):  # de volgorde is niet gegarandeerd
            a = self.antwoord(r["params"])
            if a is None:
                yield NS(custom_id=r["custom_id"], result=NS(type="errored"))
                continue
            stop, tekst = a if isinstance(a, tuple) else ("end_turn", json.dumps(a))
            yield NS(custom_id=r["custom_id"], result=NS(type="succeeded", message=NS(
                stop_reason=stop, content=[NS(type="thinking", thinking=""), NS(type="text", text=tekst)], usage=NS(input_tokens=1000, output_tokens=100))))


@pytest.fixture
def nep_claude(monkeypatch):
    def maak(antwoord):
        api = NepBatches(antwoord)
        monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
        monkeypatch.setattr(settings, "llm_budget_usd", 1000.0)
        monkeypatch.setattr(claude, "client_factory", lambda _key: api)
        monkeypatch.setattr(g, "wacht", lambda _s: None)
        return api
    yield maak
    with database.session() as s:
        s.query(LlmGebruik).filter_by(doel="gelijkenis").delete()


def _eerste_kandidaat(params):
    """Kiest de kandidaat met hetzelfde getal als de bron."""
    i = params["messages"][0]["content"].split("bepaling nummer ")[1].split()[0]
    return {"kandidaten": [_keuze(i, f"Nederlandse bepaling nummer {i}", f"Deutsche Vorschrift Nummer {i}")]}


def _geboekt():
    with database.session() as s:
        return s.execute(select(func.count(), func.sum(LlmGebruik.usd)).where(LlmGebruik.doel == "gelijkenis")).one()


def test_beoordeel_boekt_met_korting_en_betaalt_niet_twee_keer(meting, nep_claude, tmp_path):
    api = nep_claude(_eerste_kandidaat)
    us = meting.uitslagen[:4]
    with database.session() as s:
        oordelen, usd = g.beoordeel(s, us, MODEL, 5.0, tmp_path / "uit")
    assert [[k["nummer"] for k in o.keuzes] for o in oordelen] == [[u.paar.bron.split(":")[1]] for u in us]
    assert usd == pytest.approx(claude.kosten(MODEL, 4000, 400) / 2) and _geboekt() == (1, pytest.approx(usd))
    params = api.verstuurd[0][0]["params"]
    assert params["model"] == MODEL and "fallbacks" not in params  # de Batch API weigert fallbacks
    assert params["output_config"]["format"]["schema"] is g.SCHEMA
    assert params["messages"][0]["content"].count("<artikel ") == 1 + g.KANDIDATEN
    with database.session() as s:  # alles is beantwoord: dezelfde opdracht nog eens, zelfs met plafond nul
        weer, usd2 = g.beoordeel(s, us, MODEL, 0.0, tmp_path / "uit")
    assert len(api.verstuurd) == 1 and usd2 == usd and _geboekt()[0] == 1
    assert [o.keuzes for o in weer] == [o.keuzes for o in oordelen]


def _onderbreek(monkeypatch, api, us, map_, plafond=5.0):
    """Verstuurt een batch en breekt af tijdens het wachten."""
    def stop(_s):
        raise KeyboardInterrupt

    with monkeypatch.context() as m, database.session() as s:
        m.setattr(g, "wacht", stop)
        with pytest.raises(KeyboardInterrupt):
            g.beoordeel(s, us, MODEL, plafond, map_)


def test_lopende_batch_gaat_voor_ook_als_een_wettekst_verandert(meting, nep_claude, tmp_path, monkeypatch):
    api = nep_claude(_eerste_kandidaat)
    us = meting.uitslagen[:3]
    _onderbreek(monkeypatch, api, us, tmp_path)
    geschat = g.schat(MODEL, [g.opdracht(u, MODEL) for u in us])
    assert _geboekt() == (1, pytest.approx(geschat))  # de lopende batch telt mee voor het maandbudget
    nieuw = [replace(us[0], bron=replace(us[0].bron, tekst=us[0].bron.tekst + " Gewijzigd.")), *us[1:]]
    meldingen = []
    with database.session() as s:
        oordelen, usd = g.beoordeel(s, nieuw, MODEL, 5.0, tmp_path, meldingen.append)
    assert len(api.verstuurd) == 1 and [bool(o.keuzes) for o in oordelen] == [False, True, True]
    assert usd == pytest.approx(claude.kosten(MODEL, 3000, 300) / 2) and _geboekt() == (1, pytest.approx(usd))  # werkelijk, niet dubbel
    assert any("1 van 3 opdrachten hebben nog geen antwoord" in m for m in meldingen)
    # Wat al betaald is, telt mee voor het plafond; daarbinnen gaat alleen het gewijzigde artikel.
    een = g.schat(MODEL, [g.opdracht(nieuw[0], MODEL)])
    with database.session() as s:
        with pytest.raises(claude.ClaudeFout, match="boven het plafond"):
            g.beoordeel(s, nieuw, MODEL, een + usd / 2, tmp_path)
        oordelen, totaal = g.beoordeel(s, nieuw, MODEL, een + usd, tmp_path)
    assert [len(v) for v in api.verstuurd] == [3, 1] and all(o.keuzes for o in oordelen)
    assert _geboekt() == (2, pytest.approx(totaal)) and totaal == pytest.approx(claude.kosten(MODEL, 4000, 400) / 2)


def test_onderbroken_boeken_boekt_niet_dubbel(meting, nep_claude, tmp_path, monkeypatch):
    api = nep_claude(_eerste_kandidaat)
    us = meting.uitslagen[:2]
    _onderbreek(monkeypatch, api, us, tmp_path)
    voor = (tmp_path / g.STAND).read_bytes()
    for _ in range(2):  # de tweede keer alsof het bestand na het boeken niet meer bewaard werd
        (tmp_path / g.STAND).write_bytes(voor)
        with database.session() as s:
            _o, usd = g.beoordeel(s, us, MODEL, 5.0, tmp_path)
        assert _geboekt() == (1, pytest.approx(usd))


def test_onderbreking_tijdens_versturen_stopt_de_volgende_ronde(meting, nep_claude, tmp_path):
    api = nep_claude(_eerste_kandidaat)
    us = meting.uitslagen[:2]
    pad = tmp_path / g.STAND

    def valt_weg():
        assert json.loads(pad.read_text(encoding="utf-8"))["batches"][-1]["id"] is None  # de markering staat er al
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://x"))

    api.bij_versturen = valt_weg
    with database.session() as s:
        with pytest.raises(claude.ClaudeFout, match="Batch API"):
            g.beoordeel(s, us, MODEL, 5.0, tmp_path)
        api.bij_versturen = lambda: None
        with pytest.raises(claude.ClaudeFout, match="Claude Console.*beoordeling.json"):
            g.beoordeel(s, us, MODEL, 5.0, tmp_path)
        assert api.verstuurd == [] and _geboekt()[0] == 1
        pad.write_text(pad.read_text(encoding="utf-8").replace('"id": null', '"id": "geen"'), encoding="utf-8")
        oordelen, usd = g.beoordeel(s, us, MODEL, 5.0, tmp_path)
    assert len(api.verstuurd) == 1 and all(o.keuzes for o in oordelen) and _geboekt() == (1, pytest.approx(usd))


def test_geweigerde_batch_laat_niets_achter(meting, nep_claude, tmp_path):
    api = nep_claude(_eerste_kandidaat)

    def weiger():
        antwoord = httpx.Response(400, request=httpx.Request("POST", "https://x"))
        raise anthropic.BadRequestError("nee", response=antwoord, body=None)

    api.bij_versturen = weiger
    with database.session() as s:
        with pytest.raises(claude.ClaudeFout, match="Batch API"):
            g.beoordeel(s, meting.uitslagen[:2], MODEL, 5.0, tmp_path)
        assert _geboekt()[0] == 0
        api.bij_versturen = lambda: None
        assert g.beoordeel(s, meting.uitslagen[:2], MODEL, 5.0, tmp_path)[0][0].keuzes


def test_alleen_mislukte_opdrachten_gaan_opnieuw(meting, nep_claude, tmp_path):
    api = nep_claude(lambda p: None if "nummer 2 " in p["messages"][0]["content"].split("</bron>")[0] else _eerste_kandidaat(p))
    us = meting.uitslagen[:3]
    meldingen = []
    with database.session() as s:
        oordelen, _usd = g.beoordeel(s, us, MODEL, 5.0, tmp_path, meldingen.append)
        assert [o.fout for o in oordelen] == [None, "nog geen antwoord", None]
        assert "1 van 3 opdrachten mislukt: 1 errored" in meldingen
        with pytest.raises(claude.ClaudeFout, match="boven het plafond"):
            g.beoordeel(s, us, MODEL, 0.01, tmp_path)
        api.antwoord = _eerste_kandidaat
        oordelen, usd = g.beoordeel(s, us, MODEL, 5.0, tmp_path)
    assert [len(v) for v in api.verstuurd] == [3, 1] and all(o.keuzes for o in oordelen)
    assert usd == pytest.approx(claude.kosten(MODEL, 3000, 300) / 2)


def test_mislukte_antwoorden_tellen_niet_als_geen_kandidaat(meting, nep_claude, tmp_path):
    antwoorden = iter([None, ("max_tokens", '{"kandi'), ("refusal", ""), ("end_turn", "geen json"), {"kandidaten": []}])
    nep_claude(lambda _p: next(antwoorden))
    with database.session() as s:
        oordelen, _usd = g.beoordeel(s, meting.uitslagen[:5], MODEL, 5.0, tmp_path)
    assert [bool(o.fout) for o in reversed(oordelen)] == [True, True, True, True, False]
    tekst = g.rapport_oordelen("NL", "DE", oordelen)
    assert "1 van 5 paren met een bruikbaar antwoord; bij 1 geen kandidaat" in tekst


@pytest.mark.parametrize("plafond", [0.01, 0.0, float("nan")])
def test_kostenplafond(meting, nep_claude, tmp_path, plafond):
    api = nep_claude(_eerste_kandidaat)
    with database.session() as s, pytest.raises(claude.ClaudeFout, match="boven het plafond"):
        g.beoordeel(s, meting.uitslagen, MODEL, plafond, tmp_path)
    assert api.verstuurd == [] and _geboekt()[0] == 0 and not (tmp_path / g.STAND).exists()


def test_schatting_is_een_bovengrens_en_het_maandbudget_geldt(meting, nep_claude, tmp_path, monkeypatch):
    api = nep_claude(_eerste_kandidaat)
    opdrachten = [g.opdracht(u, MODEL) for u in meting.uitslagen]
    assert g.schat(MODEL, opdrachten) > claude.kosten(MODEL, 0, len(opdrachten) * g.MAX_TOKENS) * 0.5
    monkeypatch.setattr(settings, "llm_budget_usd", 0.05)
    with database.session() as s, pytest.raises(claude.ClaudeFout, match="maandbudget"):
        g.beoordeel(s, meting.uitslagen, MODEL, 100.0, tmp_path)
    assert api.verstuurd == []


# --- blinde toets ---------------------------------------------------------------------------------------------------


def _lees(pad):
    with pad.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_blinde_toets(basis, meting, tmp_path):
    uit = tmp_path / "uit"
    g.schrijf_blind(uit, 50, meting.uitslagen, [u.paar for u in meting.uitslagen], basis.corpora)
    toets, blad = _lees(uit / g.BLIND), _lees(uit / g.BLIND_ANTWOORDEN)
    assert len(toets) == len(blad) == 50 and Counter(r["soort"] for r in blad) == {"voorstel": 40, "bewust fout": 10}
    assert "bewust" not in (uit / g.BLIND).read_text(encoding="utf-8-sig") and not any(r["oordeel"] for r in toets)
    assert len({(r["artikel"], r["tegenhanger"]) for r in toets}) == 50
    assert [r["soort"] for r in blad] != sorted((r["soort"] for r in blad), reverse=True)  # niet achteraan bij elkaar
    fout = [r for r in blad if r["soort"] == "bewust fout"]
    # 3:i hoort bij § i, en de nep-zoeker zet wat dichtbij ligt bovenaan
    assert all(r["artikel"].split(":")[1].split()[0] != r["tegenhanger"].split()[1] for r in fout)
    with pytest.raises(g.GelijkenisFout, match="bestaat al"):
        g.schrijf_blind(uit, 50, meting.uitslagen, [u.paar for u in meting.uitslagen], basis.corpora)


def test_blinde_toets_met_oordelen_en_te_weinig_voorstellen(basis, meting, tmp_path):
    def oordeel(u):
        return g.Oordeel(u, keuzes=[{"nummer": u.paar.bron.split(":")[1]}])

    g.schrijf_blind(tmp_path, 20, meting.uitslagen, [u.paar for u in meting.uitslagen], basis.corpora, [oordeel(u) for u in meting.uitslagen])
    blad = _lees(tmp_path / g.BLIND_ANTWOORDEN)
    assert all(r["in correspondentietabel"] == ("ja" if r["soort"] == "voorstel" else "nee") for r in blad) and len(blad) == 20
    with pytest.raises(g.GelijkenisFout, match="Te weinig voorstellen"):
        g.schrijf_blind(tmp_path / "b", 50, meting.uitslagen, [u.paar for u in meting.uitslagen], basis.corpora, [oordeel(u) for u in meting.uitslagen[:3]])
    assert not (tmp_path / "b").exists()


def test_blinde_toets_kijkt_naar_de_hele_tabel(basis, tmp_path):
    """Een tegenhanger uit een ander thema, ook een uit het insteldeel, is niet bewust fout en staat wel in de tabel."""
    themas = [Correspondentie(titel=f"Vraag {i}", artikelen=[_lid("NL", f"3:{i}"), _lid("DE", "100")]) for i in range(1, 6)]
    us = g.meet(g.Opslag(NepZoeker()), basis.corpora, themas, "NL", "DE").uitslagen
    # Alles boven § 50 op § 90 na, en de eerste treffers, staan bij deze artikelen in een ander thema.
    ander = g.Toetspaar("Insteldeel", "NL", "DE", ("3:30", *(f"3:{i}" for i in range(1, 6))),
                        frozenset(a.nummer for a in basis.corpora["DE"] if a.nummer != "90" and (a.nummer == "5a" or int(a.nummer) < 10 or int(a.nummer) > 40)))
    g.schrijf_blind(tmp_path, 5, us, [ander, *(u.paar for u in us)], basis.corpora)
    blad = _lees(tmp_path / g.BLIND_ANTWOORDEN)
    assert [r["tegenhanger"] for r in blad if r["soort"] == "bewust fout"] == ["§ 90 BGB"]
    assert {r["in correspondentietabel"] for r in blad if r["soort"] == "voorstel"} == {"ja"}


# --- opdrachtregel --------------------------------------------------------------------------------------------------


def _cli(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["synoptikon", "gelijkenis-meten", *map(str, args)])
    try:
        return cli.main()
    except SystemExit as e:
        return e.code


def test_opdracht_met_nep_zoeker_en_nep_claude(datamap, monkeypatch, nep_claude, capsys):
    monkeypatch.setitem(g.ZOEKERS, "letterreeksen", NepZoeker)
    nep_claude(_eerste_kandidaat)
    uit = datamap / "uit"
    voor = settings.db_path.read_bytes()
    assert not _cli(monkeypatch, "--van", "nl", "--naar", "de", "--beoordeel", MODEL, "--max-usd", 5, "--blind", 10, "--uit", uit)
    tekst = capsys.readouterr().out
    assert "NL → DE" in tekst and "DE → NL" not in tekst and "beoordeeld" in tekst and "Kosten in deze map: $" in tekst
    assert len(_lees(uit / g.BLIND)) == 10 and json.loads((uit / "oordelen.json").read_text(encoding="utf-8"))
    assert settings.db_path.read_bytes() == voor  # het corpus is alleen gelezen


def test_opdracht_weigert_onvolledige_vlaggen(datamap, monkeypatch, capsys):
    monkeypatch.setitem(g.ZOEKERS, "letterreeksen", NepZoeker)
    for args, melding in [(("--beoordeel", MODEL, "--uit", datamap), "--max-usd"), (("--blind", 50), "--uit"), (("--van", "NL", "--naar", "NL"), "verschillen"),
                          (("--blind", 0, "--uit", datamap), "minstens 5")]:
        assert _cli(monkeypatch, *args) == 2
        assert melding in capsys.readouterr().err
    assert _cli(monkeypatch) == 1 and "Geen hoofdcodificatie geïmporteerd voor FR" in capsys.readouterr().err


def test_opdracht_met_letterreeksen(datamap, monkeypatch, capsys):
    pytest.importorskip("numpy")
    assert not _cli(monkeypatch, "--zoeker", "letterreeksen", "--van", "NL", "--naar", "DE", "--map", datamap / "vec")
    assert "top 50" in capsys.readouterr().out
    assert not _cli(monkeypatch, "--zoeker", "letterreeksen", "--van", "NL", "--naar", "DE", "--map", datamap / "vec")
    assert "Vectoren: 0 berekend" in capsys.readouterr().out


@pytest.mark.parametrize("model", ["claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"])
def test_huidige_modellen_hebben_een_eigen_prijs(model):
    """Zonder eigen prijs rekent `kosten` met de duurste, en weigert een proef met een laag plafond onnodig."""
    assert model in claude.PRIJZEN
    assert claude.kosten(model, 1_000_000, 1_000_000) < claude.kosten("onbekend-model", 1_000_000, 1_000_000)
