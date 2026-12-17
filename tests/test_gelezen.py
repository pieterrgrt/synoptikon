"""Laatst gelezen op de startpagina: opslaan, tonen, wissen en verwijderen."""
import pytest
from sqlalchemy import delete, func, select

from synoptikon import db as database
from synoptikon.models import Gelezen, Profiel


@pytest.fixture(autouse=True)
def schoon():
    with database.session() as s:
        s.execute(delete(Gelezen))
    yield
    with database.session() as s:
        s.execute(delete(Gelezen))


def _rijen(profiel_id: int = 1) -> list[Gelezen]:
    with database.session() as s:
        return list(s.scalars(select(Gelezen).where(Gelezen.profiel_id == profiel_id)).all())


def test_twee_artikelen_op_de_startpagina_nieuwste_eerst(client):
    assert client.get("/artikelen/NL/3:84").status_code == 200
    assert client.get("/artikelen/DE/929").status_code == 200
    html = client.get("/").text
    assert "Laatst gelezen" in html
    assert "art. 3:84 BW" in html and "§ 929 BGB" in html
    assert html.index("§ 929 BGB") < html.index("art. 3:84 BW")
    assert 'href="/artikelen/DE/929"' in html and 'href="/artikelen/NL/3:84"' in html


def test_hetzelfde_artikel_twee_keer_is_een_rij(client):
    client.get("/artikelen/NL/3:84")
    client.get("/artikelen/NL/3:84")
    rijen = _rijen()
    assert len(rijen) == 1 and rijen[0].stelsel == "NL" and rijen[0].nummer == "3:84"


def test_hooguit_twintig_bewaard_en_vijf_getoond(client):
    for i in range(1, 26):
        r = client.get(f"/artikelen/NL/1:{i}")
        assert r.status_code == 200
    assert len(_rijen()) == 20
    html = client.get("/").text
    # de vijf laatst geopende staan op de startpagina, de nieuwste bovenaan
    for i in (21, 22, 23, 24, 25):
        assert f"1:{i}" in html
    assert html.index("1:25") < html.index("1:21")
    assert "1:1" not in html and "1:20" not in html


def test_niet_ingelogd_slaat_niets_op_en_toont_geen_sectie(anoniem):
    assert anoniem.get("/artikelen/NL/3:84").status_code == 200
    assert _rijen(1) == []
    assert _rijen(2) == []
    assert "Laatst gelezen" not in anoniem.get("/").text


def test_lijst_wissen(client):
    client.get("/artikelen/NL/3:84")
    assert len(_rijen()) == 1
    r = client.post("/profiel/gelezen/wissen", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/profiel?klaar=gelezen"
    assert _rijen() == []
    assert "Laatst gelezen" not in client.get("/").text


def test_profiel_verwijderen_wist_de_lijst():
    with database.session() as s:
        p = Profiel(gebruikersnaam="test-gelezen", naam="Test", rol="lezer", taal="nl", actief=True)
        s.add(p)
        s.flush()
        s.add(Gelezen(profiel_id=p.id, stelsel="NL", nummer="3:84", titel="art. 3:84 BW"))
        pid = p.id
    with database.session() as s:
        s.delete(s.get(Profiel, pid))
    with database.session() as s:
        assert s.scalar(select(func.count()).select_from(Gelezen).where(Gelezen.profiel_id == pid)) == 0


def test_profielpagina_heeft_het_blok_en_het_formulier(client):
    html = client.get("/profiel").text
    assert 'id="gelezen"' in html and "Lijst wissen" in html and "/profiel/gelezen/wissen" in html


def test_demo_onthoudt_niets(anoniem):
    from sqlalchemy import func, select

    from synoptikon.db import session
    from synoptikon.models import Gelezen

    with session() as s:
        voor = s.scalar(select(func.count(Gelezen.id)))
    anoniem.get("/demo")
    assert anoniem.get("/artikelen/NL/6:162").status_code == 200
    with session() as s:
        assert s.scalar(select(func.count(Gelezen.id))) == voor
