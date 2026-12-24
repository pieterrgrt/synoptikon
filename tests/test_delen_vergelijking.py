"""Een vraag delen met een link zonder account: standaard uit, onraadbare code, intrekken, alleen wat de licentie toelaat."""
import pytest

from synoptikon import db as database
from synoptikon.config import settings
from synoptikon.models import Antwoord, AntwoordBron, Bron, Notitie, Vraag
from synoptikon.services import vergelijking_delen as vd

OPEN = "Openbare wettekst DELENTEST"
GESLOTEN = "Beschermde tekst DELENTEST"
NOTITIE = "Eigen notitie DELENTEST"


@pytest.fixture
def vraag():
    with database.session() as s:
        v = Vraag(slug="delen-test", titel="Overdracht van eigendom DELENTEST")
        s.add(v)
        s.flush()
        a = Antwoord(vraag_id=v.id, stelsel_code="NL", kern="Levering is nodig.")
        s.add(a)
        s.flush()
        open_ = Bron(stelsel_code="NL", soort="wet", citeertitel="art. 3:84 BW", tekst=OPEN, taal="nl",
                     url="https://wetten.overheid.nl/BWBR0005288")
        dicht = Bron(stelsel_code="NL", soort="literatuur", citeertitel="Asser 3-IV", tekst=GESLOTEN, taal="nl",
                     url="https://voorbeeld.example/asser")
        s.add_all([open_, dicht])
        s.flush()
        s.add_all([AntwoordBron(antwoord_id=a.id, bron_id=open_.id, rol="hoofdregel", notitie=NOTITIE),
                   AntwoordBron(antwoord_id=a.id, bron_id=dicht.id, rol="literatuur"),
                   Notitie(vraag_id=v.id, tekst=NOTITIE)])
    yield "delen-test"
    with database.session() as s:
        s.delete(s.query(Vraag).filter_by(slug="delen-test").one())
        for b in s.query(Bron).filter(Bron.citeertitel.in_(["art. 3:84 BW", "Asser 3-IV"])):
            s.delete(b)


def _code(slug):
    with database.session() as s:
        return s.query(Vraag).filter_by(slug=slug).one().deelcode


def test_standaard_uit(client, anoniem, vraag):
    assert settings.delen_vergelijking is False
    assert client.post(f"/vragen/{vraag}/delen").status_code == 404
    assert _code(vraag) is None
    assert "Link maken" not in client.get(f"/vragen/{vraag}").text
    # ook met een code in de database staat er niets openbaar zolang de instelling uit staat
    with database.session() as s:
        s.query(Vraag).filter_by(slug=vraag).one().deelcode = "uitgezet"
    assert anoniem.get("/delen/uitgezet").status_code == 404


def test_delen_en_intrekken(client, anoniem, vraag, monkeypatch):
    monkeypatch.setattr(settings, "delen_vergelijking", True)
    assert "Link maken" in client.get(f"/vragen/{vraag}").text
    assert anoniem.get("/delen/onbekend").status_code == 404
    assert client.post(f"/vragen/{vraag}/delen", follow_redirects=False).status_code == 303
    code = _code(vraag)
    assert code and len(code) >= 16
    assert client.post(f"/vragen/{vraag}/delen").status_code == 200  # nogmaals delen: dezelfde code
    assert _code(vraag) == code
    assert f"/delen/{code}" in client.get(f"/vragen/{vraag}").text

    r = anoniem.get(f"/delen/{code}")  # zonder account, ook zonder login-omleiding
    assert r.status_code == 200
    assert "Overdracht van eigendom DELENTEST" in r.text and "Levering is nodig." in r.text
    assert r.headers["x-robots-tag"].startswith("noindex") and r.headers["referrer-policy"] == "no-referrer"
    assert 'name="robots" content="noindex' in r.text

    client.post(f"/vragen/{vraag}/delen/intrekken")
    assert _code(vraag) is None
    assert anoniem.get(f"/delen/{code}").status_code == 404
    client.post(f"/vragen/{vraag}/delen")
    assert _code(vraag) != code  # opnieuw delen: een nieuwe code


def test_alleen_wat_mag(client, anoniem, vraag, monkeypatch):
    monkeypatch.setattr(settings, "delen_vergelijking", True)
    client.post(f"/vragen/{vraag}/delen")
    html = anoniem.get(f"/delen/{_code(vraag)}").text
    assert OPEN in html  # licentie open: tekst met bronvermelding
    assert "art. 3:84 BW" in html and "https://wetten.overheid.nl/BWBR0005288" in html
    assert GESLOTEN not in html  # onbekende licentie: alleen de citeertitel en de link
    assert "Asser 3-IV" in html and "https://voorbeeld.example/asser" in html
    assert NOTITIE not in html  # notities komen nooit mee
    assert "beheerder" not in html.lower()  # en ook de maker niet


def test_lezer_en_anoniem_kunnen_niet_delen(anoniem, vraag, monkeypatch):
    monkeypatch.setattr(settings, "delen_vergelijking", True)
    r = anoniem.post(f"/vragen/{vraag}/delen", follow_redirects=False)
    assert r.status_code == 303 and "/login" in r.headers["location"]
    assert _code(vraag) is None


def test_limiet_per_adres():
    v = vd.Verzoeken(limiet=3, venster=60)
    assert [v.toegestaan("a") for _ in range(4)] == [True, True, True, False]
    assert v.toegestaan("b")


def test_te_veel_verzoeken_geeft_429(anoniem, monkeypatch):
    monkeypatch.setattr(settings, "delen_vergelijking", True)
    monkeypatch.setattr(vd, "verzoeken", vd.Verzoeken(limiet=2, venster=60))
    assert [anoniem.get("/delen/onbekend").status_code for _ in range(3)] == [404, 404, 429]
