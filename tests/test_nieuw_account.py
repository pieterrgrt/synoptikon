"""Een nieuw account met rol lezer ziet niets van een ander en geen knoppen die hij niet mag gebruiken (issue #462)."""
import pytest

from synoptikon import db as database
from synoptikon.config import settings
from synoptikon.models import Bron, Profiel

CODE = "nieuw-account-2026"


@pytest.fixture
def lezer(anoniem, monkeypatch):
    monkeypatch.setattr(settings, "aanmeldcode", CODE)
    with database.session() as s:
        bestaat = s.query(Profiel).filter_by(gebruikersnaam="nieuwe-lezer").first() is not None
    if bestaat:
        anoniem.post("/login", data={"gebruikersnaam": "nieuwe-lezer", "wachtwoord": "geheimgeheim", "volgende": "/"})
    else:
        r = anoniem.post("/aanmelden", data={"code": CODE, "gebruikersnaam": "nieuwe-lezer", "naam": "Nieuw", "wachtwoord": "geheimgeheim",
                                             "nogmaals": "geheimgeheim"}, follow_redirects=False)
        assert r.status_code == 303
    with database.session() as s:
        assert s.query(Profiel).filter_by(gebruikersnaam="nieuwe-lezer").one().rol == "lezer"
    return anoniem


def test_bewaard_is_leeg_voor_een_nieuw_account(lezer):
    with database.session() as s:
        b = Bron(stelsel_code="NL", soort="wet", citeertitel="BW art. 3:84", vindplaats="BW 3:84", taal="nl", tekst="Tekst")
        s.add(b)
        s.flush()
        bid = b.id
    try:
        html = lezer.get("/bewaard").text
        assert "3:84" not in html
    finally:
        with database.session() as s:
            s.delete(s.get(Bron, bid))


def test_wetteksten_toont_geen_beheercommandos_aan_een_lezer(lezer):
    html = lezer.get("/wetteksten").text
    assert "synoptikon import" not in html and "import-bulk" not in html


def test_wetteksten_toont_ze_wel_aan_de_beheerder(client):
    assert "synoptikon import" in client.get("/wetteksten").text


def test_geen_nieuwe_vraag_voor_een_lezer(lezer):
    assert "/vragen/nieuw" not in lezer.get("/").text
    assert lezer.get("/vragen/nieuw").status_code == 403


def test_beheerder_ziet_de_knop_en_het_formulier(client):
    assert "/vragen/nieuw" in client.get("/").text
    assert client.get("/vragen/nieuw").status_code == 200


def test_aanmeldpagina_zegt_het_neutraal(anoniem, monkeypatch):
    monkeypatch.setattr(settings, "aanmeldcode", CODE)
    html = anoniem.get("/aanmelden").text
    assert "medestudent" not in html and "Account maken met je uitnodigingscode." in html
