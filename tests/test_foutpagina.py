"""Wie een pagina opent krijgt een foutpagina in de eigen taal; een script houdt JSON of platte tekst."""
from fastapi.testclient import TestClient

HTML = {"accept": "text/html"}


def test_onbekend_adres(client):
    r = client.get("/profiel/bestaat/niet", headers=HTML)  # elders gaat een nieuw profiel eerst langs /welkom
    assert r.status_code == 404 and 'class="fout-code">404' in r.text
    assert 'action="/opzoeken"' in r.text and "Vraag niet gevonden" not in r.text
    assert client.get("/bestaat-niet").json() == {"detail": "Not Found"}


def test_script_houdt_json(client):
    assert client.get("/bestaat-niet", headers=HTML | {"hx-request": "true"}).headers["content-type"] == "application/json"
    assert client.get("/api/wk/bestaat-niet", headers=HTML).headers["content-type"] == "application/json"


def test_taal_en_geen_zoekveld_zonder_account(anoniem):
    r = anoniem.get("/wachtlijst/bestaat-niet", headers=HTML | {"accept-language": "de"})
    assert r.status_code == 404 and "Diese Seite gibt es nicht" in r.text
    assert 'action="/opzoeken"' not in r.text


def test_kapotte_pagina(client):
    """Een fout in de code: een nette pagina zonder details, en in de taal van de bezoeker."""
    from synoptikon import main

    def stuk():
        raise RuntimeError("geheim")

    main.app.router.add_api_route("/gezond/stuk", stuk)
    try:
        r = TestClient(main.app, raise_server_exceptions=False).get("/gezond/stuk", headers=HTML | {"accept-language": "fr"})
    finally:
        main.app.router.routes.pop()
    assert r.status_code == 500 and "Une erreur" in r.text and "geheim" not in r.text
    assert "script-src 'self'" in r.headers["content-security-policy"]


def test_deelbeeld_en_pictogrammen(anoniem):
    t = anoniem.get("/wachtlijst").text
    assert 'property="og:image" content="https://' in t and 'name="theme-color"' in t
    for pad in ("/static/deelbeeld.png", "/static/favicon.svg", "/favicon.ico", "/apple-touch-icon.png", "/static/manifest.json"):
        assert anoniem.get(pad).status_code == 200


def test_geweigerd_en_ongeldig(client):
    """403 uit de middleware, koppen van een HTTPException en een getal dat geen getal is."""
    from fastapi import HTTPException, Request

    from synoptikon import main

    def dicht():
        raise HTTPException(401, "Eerst inloggen", headers={"WWW-Authenticate": "Basic"})

    def getal(n: int):
        return n

    main.app.router.add_api_route("/gezond/dicht", dicht)
    main.app.router.add_api_route("/gezond/getal/{n}", getal, methods=["GET", "POST"])
    try:
        r = client.get("/gezond/dicht", headers=HTML)
        assert r.status_code == 401 and r.headers["www-authenticate"] == "Basic" and "Eerst inloggen" in r.text
        assert client.get("/gezond/getal/x", headers=HTML).status_code == 404
        r = client.post("/gezond/getal/x", headers=HTML)
        assert r.status_code == 422 and "Dit lukte niet" in r.text
        assert client.get("/gezond/getal/x").status_code == 422
    finally:
        del main.app.router.routes[-2:]
    for koppen, soort in ((HTML, "text/html"), ({}, "text/plain")):
        r = main._geweigerd(Request({"type": "http", "method": "POST", "path": "/vragen", "query_string": b"",
                                     "headers": [(k.encode(), v.encode()) for k, v in koppen.items()]}), "Dit profiel mag alleen lezen.")
        assert r.status_code == 403 and r.media_type == soort and "Dit profiel mag alleen lezen." in r.body.decode()
