"""Zonder account: de demo (alleen lezen, geen Claude) en de juridische pagina's."""
import pytest
from sqlalchemy import select

from synoptikon.db import session
from synoptikon.models import Profiel


@pytest.mark.parametrize("pad", ["/impressum", "/datenschutz", "/licenties"])
def test_juridische_pagina_s_open(anoniem, pad):
    for taal, woord in [("de", "Marchlewskistraße 63"), ("nl", "Marchlewskistraße 63"), ("en", "Marchlewskistraße 63"),
                        ("fr", "Marchlewskistraße 63")]:
        anoniem.post("/taal", data={"taal": taal, "terug": "/"})
        r = anoniem.get(pad, follow_redirects=False)
        assert r.status_code == 200, (pad, taal)
        if pad != "/licenties":
            assert woord in r.text
        assert 'href="/impressum"' in r.text and 'href="/datenschutz"' in r.text


def test_wachtlijst_wijst_naar_demo_en_impressum(anoniem):
    html = anoniem.get("/wachtlijst").text
    assert 'href="/demo"' in html and 'href="/impressum"' in html


def test_demo_alleen_lezen(anoniem):
    r = anoniem.get("/demo", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"
    html = anoniem.get("/").text
    assert "demo-balk" in html
    with session() as s:
        p = s.scalar(select(Profiel).where(Profiel.gebruikersnaam == "demo"))
        assert p.rol == "lezer" and p.llm_grens_usd == 0 and p.wachtwoord_hash is None
        slug = s.execute(select(__import__("synoptikon.models", fromlist=["Vraag"]).Vraag.slug)).scalars().first()
    assert anoniem.get(f"/vragen/{slug}").status_code == 200
    assert anoniem.get("/stelsels").status_code == 200
    # wat namen van anderen toont of het profiel wijzigt: dicht
    for pad in ["/gedeeld", "/geschiedenis", "/profiel", "/beheer/profielen"]:
        assert anoniem.get(pad, follow_redirects=False).status_code == 403, pad
    # niets opslaan, ook niet wat een lezer wel mag
    for pad in ["/markeringen", "/leren/nieuw", "/opzoeken/x", "/klausur/nieuw", "/profiel/wachtwoord"]:
        assert anoniem.post(pad, data={}, follow_redirects=False).status_code == 403, pad
    # taal kiezen mag, en de demo volgt die taal
    anoniem.post("/taal", data={"taal": "en", "terug": "/"})
    assert 'lang="en"' in anoniem.get("/").text
    r = anoniem.post("/logout", follow_redirects=False)
    assert r.headers["location"] == "/wachtlijst"


def test_demo_niet_via_login(anoniem):
    anoniem.get("/demo")
    anoniem.post("/logout")
    r = anoniem.post("/login", data={"gebruikersnaam": "demo", "wachtwoord": "", "volgende": "/"}, follow_redirects=False)
    assert r.status_code in (401, 422)


def test_demo_uit(anoniem, monkeypatch):
    from synoptikon.config import settings

    monkeypatch.setattr(settings, "demo", False)
    assert anoniem.get("/demo", follow_redirects=False).status_code == 404
    assert 'href="/demo"' not in anoniem.get("/wachtlijst").text


@pytest.mark.parametrize("taal, opzoeken, kopie", [
    ("de", "Heute nachgeschlagen", "Wir erstellen sie von Hand"), ("nl", "Vandaag opgezocht", "We maken ze met de hand"),
    ("en", "Looked up today", "We make them by hand")])
def test_privacyverklaring_noemt_opzoekingen_en_kopieen(anoniem, taal, opzoeken, kopie):
    anoniem.post("/taal", data={"taal": taal, "terug": "/"})
    html = anoniem.get("/datenschutz").text
    assert opzoeken in html and kopie in html and "Hetzner Online GmbH" in html
