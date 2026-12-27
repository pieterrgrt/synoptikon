"""Opzoeken (één zoekingang), bewaren met één tik, en Claude (met een nep-client) voor opzoeken en onderzoek."""
import json
from types import SimpleNamespace as NS

import pytest
from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.config import settings
from synoptikon.models import Antwoord, Kaart, Onderzoek, Opzoeking, Vraag, Wettekst, WettekstArtikel
from synoptikon.services import claude, onderzoek, opzoeken


@pytest.fixture(scope="module", autouse=True)
def grundgesetz():
    """Een kleine 'bulkwet' (niet uit het register), zoals de 6.000 Duitse wetten."""
    with database.session() as s:
        if s.scalar(select(Wettekst).where(Wettekst.wet == "GG")):
            return
        w = Wettekst(stelsel_code="DE", wet_id="gg", wet="GG", stijl="Art", kern=False, versie="2026-05-06",
                     titel="Grundgesetz für die Bundesrepublik Deutschland")
        s.add(w)
        s.flush()
        for i, (nr, tekst) in enumerate([("1", "(1) Die Würde des Menschen ist unantastbar."),
                                         ("2", "(1) Jeder hat das Recht auf die freie Entfaltung seiner Persönlichkeit.")]):
            s.add(WettekstArtikel(wettekst_id=w.id, nummer=nr, tekst=tekst, pad="I. Die Grundrechte", volgorde=i))
    from synoptikon.services.artikelen import laad_wetnamen

    with database.session() as s:
        laad_wetnamen(s)


def test_wet_op_naam_en_afkorting(client):
    for q in ("Grundgesetz", "GG"):
        html = client.get("/opzoeken", params={"q": q}).text
        assert "Grundgesetz für die Bundesrepublik Deutschland" in html, q


def test_artikel_meteen_met_tekst_en_bewaren(client):
    html = client.get("/opzoeken", params={"q": "Art. 2 GG"}).text
    assert "freie Entfaltung" in html and "I. Die Grundrechte" in html
    assert 'action="/leren/snel"' in html
    # in het logboek van vandaag
    with database.session() as s:
        assert s.scalar(select(Opzoeking).where(Opzoeking.invoer == "Art. 2 GG")) is not None
    r = client.post("/leren/snel", data={"stelsel": "DE", "wet": "GG", "nummer": "2", "vak": "Staatsrecht",
                                          "terug": "/opzoeken?q=Art.%202%20GG"}, follow_redirects=False)
    assert r.status_code == 303 and "bewaard=1" in r.headers["location"]
    with database.session() as s:
        k = s.scalar(select(Kaart).where(Kaart.wet == "GG", Kaart.nummer == "2"))
        assert k is not None and k.lijst.naar_wk
    # nu met ster
    assert "★" in client.get("/opzoeken", params={"q": "Art. 2 GG"}).text


def test_onbekende_wet_wordt_gemeld(client):
    html = client.get("/opzoeken", params={"q": "art. 3:40 Xyz"}).text
    assert "ken ik niet als wet" in html and "Xyz" in html
    assert "Burgerlijk Wetboek" not in html.split("Overal gezocht")[0]


def test_vrije_zoekterm_niet_in_logboek_en_opschrift_eerst(client):
    html = client.get("/opzoeken", params={"q": "onrechtmatige daad"}).text
    assert "Onrechtmatige daad" in html.split("Overal gezocht")[0]  # de titel in de wet, vóór de full-text
    with database.session() as s:
        assert s.scalar(select(Opzoeking).where(Opzoeking.invoer == "onrechtmatige daad")) is None


def test_citaat_met_wetboek_zoekt_buiten_mijn_stelsels(client):
    """Ook als FR niet bij mijn stelsels hoort, vindt "art. 1240 C. civ." het artikel."""
    from synoptikon.routes import opzoeken as route
    from synoptikon.services import stelselkeuze

    oud = route.stelselkeuze

    def alleen_nl(db, request, ook=()):
        k = oud(db, request, ook)
        return stelselkeuze.Keuze([x for x in k.alle if x.code == "NL"], [x for x in k.alle if x.code != "NL"])

    route.stelselkeuze = alleen_nl
    try:
        html = client.get("/opzoeken", params={"q": "art. 1240 C. civ."}).text
    finally:
        route.stelselkeuze = oud
    assert "art. 1240 C. civ." in html and "Niets gevonden" not in html.split("Overal gezocht")[0]


def test_lezen_bulkwet_met_ster_en_zoeken_in_wet(client):
    with database.session() as s:
        wid = s.scalar(select(Wettekst.id).where(Wettekst.wet == "GG"))
    html = client.get(f"/stelsels/DE/wet/{wid}", params={"deel": "I. Die Grundrechte"}).text
    assert "Würde des Menschen" in html and 'action="/leren/snel"' in html
    html = client.get(f"/stelsels/DE/wet/{wid}", params={"artikel": "Würde"}).text
    assert "Gevonden in deze wet" in html and "Art. 1 GG" in html


def test_wetten_overzicht_toont_belangrijke_wetten(client):
    html = client.get("/stelsels").text
    assert "Grundgesetz für die Bundesrepublik Deutschland" in html


# --- Claude, met een nep-client -------------------------------------------------------------------------------------


class NepStream:
    def __init__(self, bericht):
        self.bericht = bericht

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.bericht


def _bericht(content, stop="end_turn"):
    return NS(content=content, stop_reason=stop, usage=NS(input_tokens=1000, output_tokens=200, cache_creation_input_tokens=0,
                                                         cache_read_input_tokens=0, server_tool_use=NS(web_search_requests=1)))


class NepClient:
    """Eerst één toolronde (artikel_lezen), dan het eindantwoord."""

    def __init__(self, eind: dict):
        self.eind = eind
        self.verzoeken = []
        self.beta = NS(messages=NS(stream=self._stream))

    def _stream(self, **params):
        self.verzoeken.append(params)
        if len(self.verzoeken) == 1:
            return NepStream(_bericht([NS(type="tool_use", id="t1", name="artikel_lezen", input={"verwijzing": "Art. 1 GG"})], "tool_use"))
        return NepStream(_bericht([NS(type="text", text=json.dumps(self.eind))]))


@pytest.fixture
def nep_claude(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test")

    def maak(eind):
        nep = NepClient(eind)
        monkeypatch.setattr(claude, "client_factory", lambda key: nep)
        return nep

    return maak


def test_opzoeken_met_claude_uitspraak_als_arrestkaart(client, nep_claude):
    nep = nep_claude(dict(soort="uitspraak", stelsel="DE", citeer="BVerfGE 65, 1 (Volkszählung)", titel="Volkszählungsurteil",
                          vindplaats="BVerfGE 65, 1", url="https://www.bundesverfassungsgericht.de", plaats="BVerfG, 15.12.1983",
                          tekst="", tekst_herkomst="geen", toelichting="Recht op informationele zelfbeschikking.",
                          artikelverwijzing="", zekerheid="hoog"))
    with database.session() as s:
        o = opzoeken.met_claude(s, 1, "Volkszählungsurteil", achtergrond=False)
        oid = o.id
    # de toolronde kreeg de lokale wettekst terug
    resultaat = json.loads(nep.verzoeken[1]["messages"][2]["content"][0]["content"])
    assert "Würde des Menschen" in resultaat["artikelen"][0]["tekst"]
    with database.session() as s:
        o = s.get(Opzoeking, oid)
        assert o.status == "klaar" and o.resultaat["bron"] == "claude"
    assert "Volkszählungsurteil" in client.get(f"/opzoeken/{oid}").text
    r = client.post(f"/opzoeken/{oid}/bewaren", data={"lijst": ""}, follow_redirects=False)
    assert r.status_code == 303
    with database.session() as s:
        o = s.get(Opzoeking, oid)
        k = s.get(Kaart, o.kaart_id)
        assert k.soort == "arrest" and k.bron.vindplaats == "BVerfGE 65, 1" and k.bron.soort == "rechtspraak"


def test_opzoeken_met_claude_artikel_krijgt_lokale_tekst(nep_claude):
    nep_claude(dict(soort="artikel", stelsel="DE", citeer="Art. 1 GG", titel="Menschenwürde", vindplaats="", url="",
                    plaats="GG", tekst="(verzonnen)", tekst_herkomst="lokaal", toelichting="", artikelverwijzing="Art. 1 GG",
                    zekerheid="hoog"))
    with database.session() as s:
        o = opzoeken.met_claude(s, 1, "menschenwürde grundgesetz", achtergrond=False)
        assert "Würde des Menschen" in o.resultaat["tekst"] and o.resultaat["nummer"] == "1" and o.resultaat["wet"] == "GG"


def test_budget_op(nep_claude, monkeypatch):
    nep_claude({})
    monkeypatch.setattr(settings, "llm_budget_usd", 0.0)
    with database.session() as s:
        o = opzoeken.met_claude(s, 1, "iets", achtergrond=False)
        assert o.status == "fout" and "budget" in o.fout


def test_onderzoek_vult_synopse_aan(client, nep_claude):
    nep_claude(dict(synthese="DE en NL komen functioneel op hetzelfde uit.", stelsels=[
        dict(code="DE", kern="Menselijke waardigheid is onaantastbaar.", analyse="Art. 1 GG.", bronnen=[
            dict(soort="wet", citeer="Art. 1 GG", titel="", vindplaats="", url="", tekst="", rol="hoofdregel", notitie="kern"),
            dict(soort="rechtspraak", citeer="BVerfG, Lüth", titel="Lüth", vindplaats="BVerfGE 7, 198", url="", tekst="",
                 rol="rechtspraak", notitie="")]),
        dict(code="XX", kern="genegeerd", analyse="", bronnen=[])]))
    with database.session() as s:
        v = Vraag(titel="Menselijke waardigheid", slug="waardigheid-test")
        v.antwoorden.append(Antwoord(stelsel_code="DE"))
        v.antwoorden.append(Antwoord(stelsel_code="NL", analyse="Mijn eigen analyse."))
        s.add(v)
        s.flush()
        onderzoek.start(s, v, ["DE", "NL"], achtergrond=False)
    with database.session() as s:
        v = s.scalar(select(Vraag).where(Vraag.slug == "waardigheid-test"))
        de, nl = v.antwoord_voor("DE"), v.antwoord_voor("NL")
        assert de.kern.startswith("Menselijke") and de.analyse.startswith(onderzoek.MARKERING)
        cites = {ab.bron.citeertitel for ab in de.bronnen}
        assert "Art. 1 GG" in cites and "BVerfG, Lüth" in cites
        wet = next(ab.bron for ab in de.bronnen if ab.bron.soort == "wet")
        assert wet.wettekst_artikel_id and "Würde" in wet.tekst
        assert nl.analyse == "Mijn eigen analyse."
        ok = s.scalar(select(Onderzoek).where(Onderzoek.vraag_id == v.id))
        assert ok.status == "klaar" and ok.usd > 0
    html = client.get("/vragen/waardigheid-test").text
    assert "functioneel op hetzelfde uit" in html


# --- Eigen opzoekingen wissen en de bewaartermijn ----------------------------------------------------------------

from datetime import datetime, timedelta, timezone  # noqa: E402


def _nu() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _opzoeking(profiel_id: int = 1, invoer: str = "test", *, dagen: float = 0, status: str = "klaar", **velden) -> int:
    with database.session() as s:
        o = Opzoeking(profiel_id=profiel_id, invoer=invoer, status=status,
                      aangemaakt=_nu() - timedelta(days=dagen), **velden)
        s.add(o)
        s.flush()
        return o.id


def _ander_profiel(naam: str) -> int:
    from synoptikon.models import Profiel

    with database.session() as s:
        p = Profiel(gebruikersnaam=naam, naam="Ander", rol="lezer", taal="nl", actief=True)
        s.add(p)
        s.flush()
        return p.id


def _wis_profiel(pid: int) -> None:
    from synoptikon.models import Profiel

    with database.session() as s:
        p = s.get(Profiel, pid)
        if p is not None:
            s.delete(p)


def test_opzoeking_wissen_per_stuk(client):
    oid = _opzoeking(1, "per-stuk-wissen")
    html = client.get("/opzoeken").text
    assert f'action="/opzoeken/{oid}/verwijder"' in html and "Deze opzoeking verwijderen?" in html
    r = client.post(f"/opzoeken/{oid}/verwijder", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/opzoeken"
    with database.session() as s:
        assert s.get(Opzoeking, oid) is None


def test_bezig_opzoeking_heeft_geen_verwijderknop(client):
    oid = _opzoeking(1, "nog-bezig", status="bezig")
    try:
        html = client.get(f"/opzoeken/{oid}").text
        assert "Claude zoekt het op" in html
        assert f"/opzoeken/{oid}/verwijder" not in html
    finally:
        with database.session() as s:
            o = s.get(Opzoeking, oid)
            if o is not None:
                s.delete(o)


def test_andermans_opzoeking_wissen_geeft_404(client):
    pid = _ander_profiel("opzoeken-ander-404")
    try:
        oid = _opzoeking(pid, "van-ander")
        assert client.post(f"/opzoeken/{oid}/verwijder").status_code == 404
        with database.session() as s:
            assert s.get(Opzoeking, oid) is not None
    finally:
        _wis_profiel(pid)


def test_kaart_blijft_staan_na_wissen_van_haar_opzoeking(client):
    from synoptikon.models import Bron, Leerlijst

    with database.session() as s:
        l = Leerlijst(profiel_id=1, naam="Test kaart blijft")
        s.add(l)
        s.flush()
        b = Bron(stelsel_code="EU", soort="rechtspraak", citeertitel="HvJ kaartblijft-test", taal="nl")
        s.add(b)
        s.flush()
        k = Kaart(lijst_id=l.id, uid="kaartblijftopzoeking01", soort="arrest", zaak="kaartblijft", bron_id=b.id)
        s.add(k)
        s.flush()
        lid, bid, kid = l.id, b.id, k.id
    try:
        oid = _opzoeking(1, "met-kaart", kaart_id=kid)
        assert client.post(f"/opzoeken/{oid}/verwijder", follow_redirects=False).status_code == 303
        with database.session() as s:
            assert s.get(Opzoeking, oid) is None
            assert s.get(Kaart, kid) is not None and s.get(Bron, bid) is not None
    finally:
        with database.session() as s:
            l = s.get(Leerlijst, lid)
            if l is not None:
                s.delete(l)
            b = s.get(Bron, bid)
            if b is not None:
                s.delete(b)


def test_alles_wissen_laat_ander_profiel_en_kaarten_staan(client):
    from synoptikon.models import Bron, Leerlijst

    pid = _ander_profiel("opzoeken-ander-alles")
    with database.session() as s:
        l = Leerlijst(profiel_id=1, naam="Test alles wissen")
        s.add(l)
        s.flush()
        b = Bron(stelsel_code="EU", soort="rechtspraak", citeertitel="HvJ alleswissen-test", taal="nl")
        s.add(b)
        s.flush()
        k = Kaart(lijst_id=l.id, uid="alleswissenopzoeking01", soort="arrest", zaak="alleswissen", bron_id=b.id)
        s.add(k)
        s.flush()
        lid, bid, kid = l.id, b.id, k.id
        eigen = Opzoeking(profiel_id=1, invoer="eigen-een", kaart_id=kid)
        eigen2 = Opzoeking(profiel_id=1, invoer="eigen-twee")
        s.add_all([eigen, eigen2])
        s.flush()
        o1, o2 = eigen.id, eigen2.id
    try:
        o3 = _opzoeking(pid, "van-ander-alles")
        html = client.get("/profiel").text
        assert 'id="opzoekingen"' in html and "Alles wissen" in html and "/profiel/opzoekingen/wissen" in html
        r = client.post("/profiel/opzoekingen/wissen", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/profiel?klaar=opzoekingen"
        with database.session() as s:
            assert s.get(Opzoeking, o1) is None and s.get(Opzoeking, o2) is None
            assert s.get(Opzoeking, o3) is not None
            assert s.get(Kaart, kid) is not None and s.get(Bron, bid) is not None
        assert "Opzoekingen gewist." in client.get("/profiel?klaar=opzoekingen").text
    finally:
        with database.session() as s:
            l = s.get(Leerlijst, lid)
            if l is not None:
                s.delete(l)
            b = s.get(Bron, bid)
            if b is not None:
                s.delete(b)
        _wis_profiel(pid)


def test_verlopen_wissen_verwijdert_ouder_dan_90_dagen():
    from synoptikon.config import OPZOEKING_BEWAARDAGEN

    assert OPZOEKING_BEWAARDAGEN == 90
    with database.session() as s:
        s.execute(delete(Opzoeking))
    oud = _opzoeking(1, "91-dagen-oud", dagen=91)
    jong = _opzoeking(1, "89-dagen-oud", dagen=89)
    bezig = _opzoeking(1, "bezig-net", dagen=1 / 24, status="bezig")
    try:
        with database.session() as s:
            assert opzoeken.verlopen_wissen(s) == 1
        with database.session() as s:
            assert s.get(Opzoeking, oud) is None
            assert s.get(Opzoeking, jong) is not None
            assert s.get(Opzoeking, bezig) is not None
    finally:
        with database.session() as s:
            for oid in (oud, jong, bezig):
                o = s.get(Opzoeking, oid)
                if o is not None:
                    s.delete(o)


def test_bijwerken_wist_verlopen_opzoekingen_en_noemt_het_aantal(monkeypatch, capsys):
    from types import SimpleNamespace as NS

    from synoptikon import cli
    from synoptikon.importers import bijwerken

    class NepRonde:
        def __init__(self, *a, **kw):
            self.gestopt = None

        def draai(self):
            return [NS(gecontroleerd=0, gewijzigd=0, nieuw=0, fouten=0)]

    monkeypatch.setattr(bijwerken, "Ronde", NepRonde)
    with database.session() as s:
        s.execute(delete(Opzoeking))
    oud = _opzoeking(1, "nachtronde-oud", dagen=91)
    try:
        args = NS(bron=None, stelsel=None, deel=None, droog=False, max_minuten=None, limiet=None)
        assert cli.cmd_bijwerken(args) == 0
        uit = capsys.readouterr().out
        assert "1 verlopen opzoekingen gewist" in uit
        with database.session() as s:
            assert s.get(Opzoeking, oud) is None
    finally:
        with database.session() as s:
            o = s.get(Opzoeking, oud)
            if o is not None:
                s.delete(o)


@pytest.mark.parametrize("taal", ["nl", "de", "en"])
def test_privacyverklaring_noemt_de_bewaartermijn(anoniem, taal):
    from synoptikon.config import OPZOEKING_BEWAARDAGEN

    anoniem.post("/taal", data={"taal": taal, "terug": "/"})
    html = anoniem.get("/datenschutz").text
    assert str(OPZOEKING_BEWAARDAGEN) in html
