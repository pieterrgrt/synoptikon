"""Equivalenten: per artikel in een ander stelsel laten zoeken, natrekken en in een thema zetten."""
import json
from datetime import timedelta
from types import SimpleNamespace as NS

import pytest
from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.config import settings
from synoptikon.models import Correspondentie, Equivalent, Profiel, Wettekst, WettekstArtikel, now
from synoptikon.services import claude, equivalenten
from synoptikon.services.artikelen import Ref

BRON = Ref("NL", "9:901")
BLOK = "/artikelen/equivalenten"


class Stroom:
    def __init__(self, bericht):
        self.bericht = bericht

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.bericht


@pytest.fixture
def nep(monkeypatch):
    """Een nep-client die meteen het eindantwoord geeft; `verzoeken` houdt bij wat er gevraagd is."""
    verzoeken = []
    antwoord = dict(thema="test: schade vergoeden", samenvatting="Zo regelt DE het.", equivalenten=[
        dict(verwijzing="§ 9901 BGB", soort="zelfde functie", toelichting="Zelfde probleem."),
        dict(verwijzing="§ 9901 BGB", soort="deels", toelichting="dubbel"),
        dict(verwijzing="§ 9999 BGB", soort="deels", toelichting="verzonnen")])

    def stream(**params):
        verzoeken.append(params)
        return Stroom(NS(content=[NS(type="text", text=json.dumps(antwoord))], stop_reason="end_turn", usage=NS(
            input_tokens=1000, output_tokens=100, cache_creation_input_tokens=0, cache_read_input_tokens=0, server_tool_use=None)))

    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")
    monkeypatch.setattr(claude, "client_factory", lambda _key: NS(beta=NS(messages=NS(stream=stream))))
    return NS(verzoeken=verzoeken, antwoord=antwoord)


@pytest.fixture(autouse=True)
def wetten():
    with database.session() as s:
        ids = []
        for code, nr, tekst in (("NL", BRON.nummer, "Wie schade veroorzaakt, vergoedt die."), ("DE", "9901", "Wer Schaden verursacht, ersetzt ihn.")):
            w = Wettekst(stelsel_code=code, wet_id=f"test-eq-{code}", titel=f"Testwet {code}", versie="2026-01-01")
            s.add(w)
            s.flush()
            s.add(WettekstArtikel(wettekst_id=w.id, nummer=nr, tekst=tekst, volgorde=1))
            ids.append(w.id)
    yield
    with database.session() as s:
        s.execute(delete(Equivalent))
        for c in s.scalars(select(Correspondentie).where(Correspondentie.titel.like("test: %"))):
            s.delete(c)
        s.execute(delete(WettekstArtikel).where(WettekstArtikel.wettekst_id.in_(ids)))
        s.execute(delete(Wettekst).where(Wettekst.id.in_(ids)))


def _zoek(codes=("DE",)):
    with database.session() as s:
        return equivalenten.start(s, 1, BRON, list(codes), achtergrond=False)


def test_alleen_wat_in_de_wet_staat_is_een_equivalent(nep):
    [eid] = _zoek()
    with database.session() as s:
        e = s.get(Equivalent, eid)
        assert e.status == "klaar" and e.usd > 0
        assert [(x["nummer"], x["soort"]) for x in e.resultaat["equivalenten"]] == [("9901", "zelfde functie")]
        assert e.resultaat["niet_gevonden"] == ["§ 9999 BGB"]
    vraag = nep.verzoeken[0]
    assert "Wie schade veroorzaakt" in vraag["messages"][0]["content"] and "DE:" in vraag["messages"][0]["content"]
    assert all(t["name"] != "web_search" for t in vraag["tools"])


def test_opnieuw_zoeken_vervangt_en_lopend_start_niet_dubbel(nep):
    assert _zoek() == _zoek()
    with database.session() as s:
        [e] = s.scalars(select(Equivalent)).all()
        e.status, e.gestart = "bezig", now().replace(tzinfo=None)
    assert _zoek() == []
    with database.session() as s:
        e = s.scalar(select(Equivalent))
        e.gestart = e.gestart - equivalenten.VASTGELOPEN - timedelta(minutes=1)
    assert len(_zoek()) == 1


def test_budget_op_geeft_een_fout(nep, monkeypatch):
    monkeypatch.setattr(settings, "llm_budget_usd", 0.0)
    [eid] = _zoek()
    with database.session() as s:
        e = s.get(Equivalent, eid)
        assert e.status == "fout" and "budget" in e.fout
    assert nep.verzoeken == []


def test_pagina_zoekt_toont_en_koppelt(client, nep, monkeypatch):
    html = client.get(BRON.url).text
    assert "Equivalenten zoeken" in html and 'id="equivalenten"' in html and 'name="naar" value="NL"' not in html
    # de achtergrondthread vervangen: de test mag niet op tijd leunen
    echt = equivalenten.start
    monkeypatch.setattr(equivalenten, "start", lambda db, pid, ref, codes: echt(db, pid, ref, codes, achtergrond=False))
    data = {"stelsel": "NL", "nummer": BRON.nummer, "wet": ""}
    r = client.post(BLOK, data={**data, "naar": ["DE"]}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].endswith("#equivalenten")
    with database.session() as s:
        eid = s.scalar(select(Equivalent.id))
    for html in (client.get(BRON.url).text, client.get(f"{BLOK}/{eid}").text):
        assert "§ 9901 BGB" in html and "Zelfde probleem." in html and "Wer Schaden verursacht" in html
        assert "§ 9999 BGB" in html and "data-bezig" not in html
    assert client.post(f"{BLOK}/{eid}/koppel", data={"n": 5, "titel": "test: x"}).status_code == 404
    assert client.post(f"{BLOK}/{eid}/koppel", data={"n": 0, "titel": " "}).status_code == 400
    for _keer in range(2):  # twee keer koppelen geeft geen dubbele leden
        assert client.post(f"{BLOK}/{eid}/koppel", data={"n": 0, "titel": "test: schade"}, follow_redirects=False).status_code == 303
    with database.session() as s:
        c = s.scalar(select(Correspondentie).where(Correspondentie.titel == "test: schade"))
        assert [(a.stelsel_code, a.nummer, a.rol, a.geverifieerd) for a in c.artikelen] == [
            ("NL", BRON.nummer, "hoofdregel", True), ("DE", "9901", "zelfde functie", True)]
    assert "staat in een thema" in client.get(BRON.url).text


def test_alleen_de_lopende_kolom_ververst(client, nep):
    _zoek()
    with database.session() as s:
        klaar = s.scalar(select(Equivalent.id))
        e = Equivalent(stelsel_code="NL", nummer=BRON.nummer, naar="FR", profiel_id=1, status="bezig")
        s.add(e)
        s.flush()
        loopt = e.id
    html = client.get(BRON.url).text
    assert f'data-bezig="{BLOK}/{loopt}"' in html and f'data-bezig="{BLOK}/{klaar}"' not in html
    assert html.count('id="equivalenten"') == 1 and "§ 9901 BGB" in html
    kolom = client.get(f"{BLOK}/{loopt}").text
    assert "data-bezig" in kolom and "§ 9901 BGB" not in kolom


def test_wachtende_zoektocht_telt_vanaf_de_laatste_voortgang(nep, monkeypatch):
    with database.session() as s:
        ids = []
        for naar in ("DE", "FR"):
            e = Equivalent(stelsel_code="NL", nummer=BRON.nummer, naar=naar, profiel_id=1, status="wacht",
                           gestart=now().replace(tzinfo=None) - 2 * equivalenten.VASTGELOPEN)
            s.add(e)
            s.flush()
            ids.append(e.id)
    gezien = []

    def loop(db, *a, **kw):
        gezien.append([equivalenten.loopt(e) for e in db.scalars(select(Equivalent).order_by(Equivalent.id))])
        return nep.antwoord, 0.1

    monkeypatch.setattr(claude, "loop", loop)
    with database.session() as s:
        equivalenten._draai(ids, s)
    assert gezien == [[True, True], [False, True]]


def test_ongeldige_keuzes(client, nep):
    data = {"stelsel": "NL", "nummer": BRON.nummer}
    assert client.post(BLOK, data=data).status_code == 400
    assert client.post(BLOK, data={**data, "naar": ["NL"]}).status_code == 400  # het eigen stelsel
    assert client.post(BLOK, data={**data, "nummer": "9:999", "naar": ["DE"]}).status_code == 404
    assert nep.verzoeken == []


def test_andere_profielen_zien_geen_voorstellen(client, nep):
    _zoek()
    with database.session() as s:
        s.get(Profiel, 1).rol = "redacteur"
    try:
        html = client.get(BRON.url).text
        assert "§ 9901 BGB" not in html and "Equivalenten zoeken" not in html
        data = {"stelsel": "NL", "nummer": BRON.nummer, "naar": ["DE"]}
        assert client.post(BLOK, data=data).status_code == 403
        with database.session() as s:
            eid = s.scalar(select(Equivalent.id))
        assert client.get(f"{BLOK}/{eid}").status_code == 403
        assert client.post(f"{BLOK}/{eid}/koppel", data={"n": 0, "titel": "test: x"}).status_code == 403
    finally:
        with database.session() as s:
            s.get(Profiel, 1).rol = "beheerder"
