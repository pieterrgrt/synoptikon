"""De doorsnede op de hoofdpagina: verdiepingen uit de database, en alleen een citaat dat nu in de wet staat."""
import pytest

from synoptikon import db as database
from synoptikon.models import Wettekst, WettekstArtikel
from synoptikon.services import doorsnede


def _tekst(code):
    return " ".join(t for _rol, t in doorsnede.WETBOEKEN[code].zin)


def _pad(code, laag, titel):
    return f"{laag[0].strip()} {laag[1]} › {titel}"


@pytest.fixture
def wetboeken():
    """Het BW als losse boeken en het BGB als één wet, met de regel in de tweede titel van het juiste boek."""
    ids = []
    with database.session() as s:
        for code in ("NL", "DE"):
            wb = doorsnede.WETBOEKEN[code]
            w = None
            for i, laag in enumerate(wb.lagen):
                if w is None or code == "NL":
                    titel = f"Burgerlijk Wetboek {laag[0].strip()}" if code == "NL" else "Bürgerliches Gesetzbuch"
                    w = Wettekst(stelsel_code=code, wet_id=f"test-ds-{code}-{i}", titel=titel, versie="2099-01-01")
                    s.add(w)
                    s.flush()
                    ids.append(w.id)
                regel = laag[2] == "zakelijk"
                for j, (nr, titel, tekst) in enumerate([
                        (f"ds{i}a", "Titel 1", "x"), (f"ds{i}b", "Titel 1", "x"),
                        (wb.nummer if regel else f"ds{i}c", "Titel 2", f"1. {_tekst(code)}\n\n2. Meer." if regel else "x")]):
                    s.add(WettekstArtikel(wettekst_id=w.id, nummer=nr, tekst=tekst, pad=_pad(code, laag, titel),
                                          volgorde=i * 10 + j))
    doorsnede._cache.clear()
    yield
    with database.session() as s:
        for i in ids:
            s.delete(s.get(Wettekst, i))
    doorsnede._cache.clear()


def test_verdiepingen_kamers_en_lijn(wetboeken):
    with database.session() as s:
        nl, de = doorsnede.huizen(s)
    assert (nl.code, de.code) == ("NL", "DE")
    assert len(nl.verdiepingen) == 10 and len(de.verdiepingen) == 5
    assert all(v.kamers == [2, 1] for v in nl.verdiepingen + de.verdiepingen)
    boek5 = nl.verdiepingen[4]
    assert boek5.doel == 1 and boek5.links == 66.7
    assert nl.onder == 5 and de.onder == 2
    assert nl.antwoord == "één jaar" and de.antwoord == "sechs Monaten"


def test_gewijzigde_wet_valt_weg(wetboeken):
    """Een citaat dat niet meer letterlijk in de wet staat, wordt niet getoond; zonder vergelijking geen doorsnede."""
    with database.session() as s:
        a = s.query(WettekstArtikel).filter_by(nummer="973").order_by(WettekstArtikel.id.desc()).first()
        a.tekst = a.tekst.replace("sechs Monaten", "drei Monaten")
        s.flush()
        doorsnede._cache.clear()
        assert doorsnede.huizen(s) == []


def test_op_beide_voorkanten(client, anoniem, wetboeken):
    start = client.get("/").text
    assert 'id="wb-DE"' in start and "sechs Monaten" in start and 'href="/artikelen/NL/5:6"' in start
    wachtlijst = anoniem.get("/wachtlijst").text
    assert "sechs Monaten" in wachtlijst
    assert "/artikelen/" not in wachtlijst, "zonder account geen link naar een pagina achter de login"


def test_zonder_wetteksten_geen_doorsnede(client):
    doorsnede._cache.clear()
    r = client.get("/")
    assert r.status_code == 200 and 'class="doorsnede"' not in r.text
