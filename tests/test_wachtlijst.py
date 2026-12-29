"""Wachtlijst: aanmelden zonder account, weghalen, en het bericht bij de opening."""
from sqlalchemy import select

from synoptikon import cli
from synoptikon.db import session
from synoptikon.models import Wachtlijst


def _adressen():
    with session() as s:
        return {r.email: r.taal for r in s.scalars(select(Wachtlijst))}


def test_anoniem_naar_wachtlijst(anoniem, client):
    r = anoniem.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/wachtlijst"
    html = anoniem.get("/wachtlijst").text
    assert 'name="email"' in html and 'href="/login"' in html
    assert client.get("/", follow_redirects=False).status_code == 200  # ingelogd blijft / de app


def test_aanmelden_en_weghalen(anoniem):
    anoniem.post("/taal", data={"taal": "de", "terug": "/wachtlijst"})
    r = anoniem.post("/wachtlijst", data={"email": " Iemand@Example.org ", "actie": "op"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/wachtlijst?stand=op"
    assert "Warteliste" in anoniem.get(r.headers["location"]).text
    anoniem.post("/wachtlijst", data={"email": "iemand@example.org", "actie": "op"})  # dubbel: geen fout
    assert _adressen().get("iemand@example.org") == "de"
    assert anoniem.post("/wachtlijst", data={"email": "geen-adres"}).status_code == 400
    anoniem.post("/wachtlijst", data={"email": "bot@example.org", "website": "x"})  # verborgen veld ingevuld
    assert "bot@example.org" not in _adressen()
    r = anoniem.post("/wachtlijst", data={"email": "iemand@example.org", "actie": "af"}, follow_redirects=False)
    assert r.headers["location"] == "/wachtlijst?stand=af" and "iemand@example.org" not in _adressen()


def test_bericht_bij_opening(anoniem, tmp_path, monkeypatch):
    from synoptikon.config import settings

    for adres, taal in [("a@example.org", "nl"), ("b@example.org", "de")]:
        anoniem.post("/taal", data={"taal": taal, "terug": "/wachtlijst"})
        anoniem.post("/wachtlijst", data={"email": adres})
    (tmp_path / "opening.txt").write_text("Synoptikon is open\n\nZie https://example.org\n", encoding="utf-8")
    (tmp_path / "opening.de.txt").write_text("Synoptikon ist offen\n\nSiehe https://example.org\n", encoding="utf-8")

    verstuurd = []

    class NepSMTP:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): pass
        def login(self, *a): pass
        def send_message(self, m): verstuurd.append((m["To"], m["Subject"], m.get_content()))

    monkeypatch.setattr("smtplib.SMTP", NepSMTP)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.org")
    monkeypatch.setattr(settings, "smtp_van", "synoptikon@example.org")
    assert cli.main(["wachtlijst", "--tekst", str(tmp_path / "opening.txt")]) == 0  # proef
    assert not verstuurd and {"a@example.org", "b@example.org"} <= set(_adressen())
    assert cli.main(["wachtlijst", "--tekst", str(tmp_path / "opening.txt"), "--doen"]) == 0
    assert ("b@example.org", "Synoptikon ist offen", "Siehe https://example.org\n") in verstuurd
    assert ("a@example.org", "Synoptikon is open", "Zie https://example.org\n") in verstuurd
    assert _adressen() == {}


class _NepSMTP:
    verstuurd: list = []

    def __init__(self, *a, **k): pass
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def starttls(self): pass
    def login(self, *a): pass
    def send_message(self, m): _NepSMTP.verstuurd.append(m)


def _mail_aan(monkeypatch):
    from synoptikon.config import settings
    from synoptikon.services import mail

    _NepSMTP.verstuurd = []
    monkeypatch.setattr("smtplib.SMTP", _NepSMTP)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.org")
    monkeypatch.setattr(settings, "smtp_van", "synoptikon@example.org")
    monkeypatch.setattr(mail, "_verstuurd", [])
    return mail


def test_bevestiging_bij_aanmelden(anoniem, monkeypatch):
    _mail_aan(monkeypatch)
    anoniem.post("/taal", data={"taal": "de", "terug": "/wachtlijst"})
    assert "Bestätigung" in anoniem.get("/wachtlijst").text
    anoniem.post("/wachtlijst", data={"email": "nieuw@example.org"})
    assert len(_NepSMTP.verstuurd) == 1
    m = _NepSMTP.verstuurd[0]
    assert m["To"] == "nieuw@example.org" and m["Subject"] == "Du stehst auf der Warteliste von Synoptikon"
    assert "/wachtlijst?email=nieuw%40example.org#aanmelden" in m.get_content()
    anoniem.post("/wachtlijst", data={"email": "nieuw@example.org"})  # opnieuw: geen tweede bevestiging
    anoniem.post("/wachtlijst", data={"email": "bot@example.org", "website": "x"})  # bot: niets
    assert len(_NepSMTP.verstuurd) == 1
    # de afmeldlink zet het adres klaar
    assert 'value="nieuw@example.org"' in anoniem.get("/wachtlijst?email=nieuw@example.org").text
    assert 'value="&lt;x&gt;"' not in anoniem.get("/wachtlijst?email=<x>").text


def test_bevestigingen_hebben_een_uurmaximum(anoniem, monkeypatch):
    mail = _mail_aan(monkeypatch)
    monkeypatch.setattr(mail, "PER_UUR", 2)
    for i in range(4):
        anoniem.post("/wachtlijst", data={"email": f"p{i}@example.org"})
    assert len(_NepSMTP.verstuurd) == 2
    assert {"p2@example.org", "p3@example.org"} <= set(_adressen()), "aanmelden zelf blijft werken"


def test_zonder_smtp_geen_belofte_van_bevestiging(anoniem):
    html = anoniem.get("/wachtlijst").text
    assert "bevestiging" not in html.lower()


def test_opening_met_opgemaakte_versie_en_proefbericht(anoniem, tmp_path, monkeypatch):
    _mail_aan(monkeypatch)
    anoniem.post("/wachtlijst", data={"email": "html@example.org"})
    _NepSMTP.verstuurd.clear()
    voor = _adressen()
    (tmp_path / "opening.txt").write_text("Open\n\nPlatte tekst\n", encoding="utf-8")
    (tmp_path / "opening.html").write_text("<p>Opgemaakt</p>", encoding="utf-8")
    basis = ["wachtlijst", "--tekst", str(tmp_path / "opening.txt")]
    # proefbericht: alleen naar het opgegeven adres, de wachtlijst blijft staan
    assert cli.main([*basis, "--naar", "proef@example.org"]) == 0
    assert [m["To"] for m in _NepSMTP.verstuurd] == ["proef@example.org"] and _adressen() == voor
    _NepSMTP.verstuurd.clear()
    assert cli.main([*basis, "--doen"]) == 0
    m = next(m for m in _NepSMTP.verstuurd if m["To"] == "html@example.org")
    assert m.get_body(("plain",)).get_content() == "Platte tekst\n"
    assert "Opgemaakt" in m.get_body(("html",)).get_content()
    # een Duitse tekst zonder Duitse opmaak krijgt niet de Nederlandse
    (tmp_path / "opening.de.txt").write_text("Offen\n\nText\n", encoding="utf-8")
    _NepSMTP.verstuurd.clear()
    assert cli.main([*basis, "--naar", "proef@example.org", "--taal", "de"]) == 0
    assert _NepSMTP.verstuurd[0].get_body(("html",)) is None
