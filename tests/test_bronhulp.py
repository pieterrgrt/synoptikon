"""Stelsels zonder bron: het filter op /dekking en zelf een bron aandragen (#365)."""
import re

import pytest
from sqlalchemy import delete, select

from synoptikon.db import session
from synoptikon.importers import bronnen_wereld
from synoptikon.models import BronTip
from synoptikon.services import bronhulp, dekking

ZONDER = [c for c, b in bronnen_wereld.per_code().items() if bronnen_wereld.status(b) == "geen_bron"]


@pytest.fixture(autouse=True)
def schoon():
    yield
    with session() as s:
        s.execute(delete(BronTip))
        s.commit()


def _tips():
    with session() as s:
        return list(s.scalars(select(BronTip)))


def test_indeling_kent_alleen_stelsels_uit_de_inventaris():
    assert set(bronhulp.SOORT) | set(bronhulp._ADRES) <= set(bronnen_wereld.per_code())
    assert sum(len(c.split()) for c in bronhulp._CODES.values()) == len(bronhulp.SOORT)  # geen code dubbel


def test_elk_stelsel_zonder_bron_staat_in_precies_een_soort():
    with session() as s:
        groepen = bronhulp.groepen([r for g in dekking.wereld(s) for r in g.regels])
    codes = [r.code for rs in groepen.values() for r in rs]
    assert sorted(c for s, rs in groepen.items() if s != "selectie" for c in (r.code for r in rs)) == sorted(ZONDER)


def test_site_uit_de_omschrijving():
    assert bronhulp.site("HU", "Nemzeti Jogszabálytár (njt.hu)") == "https://njt.hu"
    assert bronhulp.site("SD", "Ministry (moj.gov.sd/sudanlaws).") == "https://moj.gov.sd/sudanlaws"
    assert bronhulp.site("KI", "x (parliament.gov.ki)") == "https://www.parliament.gov.ki"
    assert bronhulp.site("CF", "geen site") is None and bronhulp.site("CF", None) is None


@pytest.mark.parametrize("url, goed", [
    ("https://njt.hu/a?b=1", "https://njt.hu/a?b=1"), (" njt.hu/a ", "https://njt.hu/a"), ("http://a.b", "http://a.b"),
    ("javascript:alert(1)", None), ("javascript://a.b/%0aalert(1)", None), ("ftp://a.b", None), ("https://", None),
    ("https://localhost", None), ("https://u:p@a.b", None), ("https://a.b/x y", None), ("https://[a", None), ("", None),
    ("https://a.b:abc", None), ("https://a.b:99999", None), ("https://.", None), ("https://a.b:8443/x", "https://a.b:8443/x"),
    ("https://a.b/" + "x" * 1000, None)])
def test_alleen_een_gewoon_webadres(url, goed):
    assert bronhulp.lees_url(url) == goed


def test_filter_toont_alleen_die_soort(client):
    code = next(c for c in ZONDER if bronhulp.soort(c) == "toestemming")
    ander = next(c for c in ZONDER if bronhulp.soort(c) == "openen")
    heel = client.get("/dekking").text
    assert 'href="/dekking?hulp=openen#helpen"' in heel and 'class="dekking-groep"' in heel
    html = client.get("/dekking?hulp=toestemming").text
    assert f'id="hulp-{code}"' in html and f'id="hulp-{ander}"' not in html and 'class="dekking-groep"' not in html
    assert 'class="dekking-groep"' in client.get("/dekking?hulp=onzin").text


def test_aandragen_bijwerken_en_weghalen(client):
    code = next(c for c in ZONDER if bronhulp.soort(c) == "openen")
    data = {"stelsel": code, "url": "https://voorbeeld.test/wet.pdf", "naam": "<b>Wet</b>", "versie": "2026-01-31", "voorwaarden": "vrij"}
    r = client.post("/dekking/bron", data=data, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/dekking?hulp=openen#hulp-{code}"
    client.post("/dekking/bron", data=data | {"voorwaarden": "CC BY"})
    [t] = _tips()
    assert (t.stelsel_code, str(t.versie), t.voorwaarden) == (code, "2026-01-31", "CC BY")
    html = client.get("/dekking?hulp=openen").text
    assert "https://voorbeeld.test/wet.pdf" in html and "&lt;b&gt;Wet" in html and "31-01-2026" in html
    client.post(f"/dekking/bron/{t.id}/weg")
    assert _tips() == []
    assert client.post(f"/dekking/bron/{t.id}/weg").status_code == 404


def test_fout_adres_of_datum_wordt_niet_bewaard(client):
    code = ZONDER[0]
    for extra in ({"url": "javascript:alert(1)"}, {"url": "https://a.b", "versie": "gisteren"}):
        r = client.post("/dekking/bron", data={"stelsel": code} | extra)
        assert "Niet bewaard" in r.text
    for onbekend in ("ZZ", "NL"):  # NL heeft een bron
        assert client.post("/dekking/bron", data={"stelsel": onbekend, "url": "https://a.b"}).status_code == 404
    assert _tips() == []


def test_alleen_de_beheerder(client, anoniem, monkeypatch):
    code = next(c for c in ZONDER if bronhulp.soort(c) == "openen")
    client.post("/dekking/bron", data={"stelsel": code, "url": "https://voorbeeld.test/x"})
    [t] = _tips()
    anoniem.post("/dekking/bron", data={"stelsel": code, "url": "https://voorbeeld.test/y"})
    monkeypatch.setattr("synoptikon.routes.stelsels.is_beheerder", lambda request: False)
    assert client.post("/dekking/bron", data={"stelsel": code, "url": "https://voorbeeld.test/y"}).status_code == 403
    assert client.post(f"/dekking/bron/{t.id}/weg").status_code == 403
    html = client.get("/dekking?hulp=openen").text
    assert "voorbeeld.test" not in html and not re.search(r'action="/dekking/bron', html)
    assert len(_tips()) == 1


def test_opdracht_toont_wat_is_aangedragen(client, capsys):
    from synoptikon.cli import cmd_brontips

    client.post("/dekking/bron", data={"stelsel": ZONDER[0], "url": "https://voorbeeld.test/x", "naam": "Wet"})
    assert cmd_brontips(None) == 0
    assert f"{ZONDER[0]}\thttps://voorbeeld.test/x\tWet" in capsys.readouterr().out
