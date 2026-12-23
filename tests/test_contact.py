"""Contactformulier: zonder account een bericht sturen; er gaat alleen mail naar het contactadres."""
import pytest

from synoptikon.config import settings
from synoptikon.services import mail

GOED = {"naam": "Ada", "email": "ada@example.org", "bericht": "Klopt deze vertaling?"}


@pytest.fixture
def verstuurd(monkeypatch):
    uit = []

    class NepSMTP:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): pass
        def login(self, *a): pass
        def send_message(self, m): uit.append(m)

    monkeypatch.setattr("smtplib.SMTP", NepSMTP)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.org")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_van", "synoptikon@example.org")
    monkeypatch.setattr(mail, "_contact", [])
    return uit


def test_bericht_gaat_naar_het_contactadres(anoniem, verstuurd):
    assert 'name="bericht"' in anoniem.get("/contact").text
    r = anoniem.post("/contact", data=GOED, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/contact?stand=verstuurd"
    assert 'name="bericht"' not in anoniem.get(r.headers["location"]).text
    assert len(verstuurd) == 1  # de bezoeker krijgt zelf niets
    m = verstuurd[0]
    assert m["To"] == "synoptikon@regoort.me" and m["Reply-To"] == "ada@example.org"
    assert "Klopt deze vertaling?" in m.get_content() and "Ada" in m.get_content()


def test_ongeldig_of_bot_verstuurt_niets(anoniem, verstuurd):
    for fout in ({"email": "geen-adres"}, {"email": "a@b.org\nBcc: c@d.org"}, {"bericht": "  "}, {"bericht": "x" * 5001}):
        assert anoniem.post("/contact", data=GOED | fout).status_code == 400, fout
    anoniem.post("/contact", data=GOED | {"website": "x"})
    assert verstuurd == []
    assert "&lt;b&gt;" in anoniem.post("/contact", data=GOED | {"email": "x", "bericht": "<b>"}).text


@pytest.mark.parametrize("adres", ["a@[b.org", "a:;@b.org", "a,x@evil.org", "<a@b.org>", '"a"@b.org'])
def test_adres_met_leestekens_geweigerd(anoniem, verstuurd, adres):
    r = anoniem.post("/contact", data=GOED | {"email": adres})
    assert r.status_code == 400 and GOED["bericht"] in r.text and verstuurd == []


def test_regeleinden_tellen_als_een_teken(anoniem, verstuurd):
    lang = "\r\n".join(["x" * 49] * 100)  # 4999 tekens in de browser, 5098 over de lijn
    assert anoniem.post("/contact", data=GOED | {"bericht": lang}, follow_redirects=False).status_code == 303
    r = anoniem.post("/contact", data=GOED | {"bericht": "x" * 5001 + "einde"})
    assert r.status_code == 400 and "einde" in r.text


def test_uurmaximum_en_mislukken_worden_gezegd(anoniem, verstuurd, monkeypatch):
    monkeypatch.setattr(mail, "CONTACT_PER_UUR", 1)
    anoniem.post("/contact", data=GOED)
    r = anoniem.post("/contact", data=GOED)
    assert r.status_code == 503 and "Klopt deze vertaling?" in r.text and "synoptikon@regoort.me" in r.text
    assert len(verstuurd) == 1


def test_zonder_mail_alleen_het_adres(anoniem, monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", None)
    html = anoniem.get("/contact").text
    assert 'name="bericht"' not in html and "mailto:synoptikon@regoort.me" in html
    assert anoniem.post("/contact", data=GOED).status_code == 503


@pytest.mark.parametrize("taal", ["de", "nl", "en"])
def test_impressum_wijst_naar_het_formulier(anoniem, taal):
    anoniem.post("/taal", data={"taal": taal, "terug": "/"})
    assert anoniem.get("/impressum").text.count('href="/contact"') >= 2  # in de tekst en onderaan
