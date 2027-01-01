"""Een hele wet zelf toevoegen (#516): lezen van de tekst, voorbeeld, opslaan, corrigeren, afschermen en verwijderen."""
import pytest
from sqlalchemy import delete, select

from synoptikon import db as database, verborgen
from synoptikon.importers import bronnen_wereld
from synoptikon.models import Stelsel, Wettekst
from synoptikon.services import eigen_wet, tellingen, zoeken

from test_nieuw_account import lezer  # noqa: F401

CODE = next(c for c, b in bronnen_wereld.per_code().items() if bronnen_wereld.status(b) == "geen_bron" and c.isalpha() and len(c) == 2)
WOORD = "eigenwettestwoord"
TEKST = f"""Wet op het testen

Hoofdstuk 1 Algemeen
Artikel 1 Begripsbepaling
Een {WOORD} is een voorbeeld.
Artikel 2
Tweede artikel.
Artikel 4. Na een gat
Derde artikel.
Artikel 2
Dubbel.
"""


@pytest.fixture(autouse=True)
def schoon():
    yield
    with database.session() as s:
        for w in s.scalars(select(Wettekst).where(Wettekst.eigen.is_(True))):
            s.delete(w)
        s.commit()
    tellingen._cache.clear()


def _voeg_toe(client, tekst=TEKST, actie="opslaan", **extra):
    data = dict(titel="Testwet", taal="en", bron_url="https://voorbeeld.test/w", versie="2026-12-31", voorwaarden="niet verspreiden", actie=actie, tekst=tekst) | extra
    return client.post(f"/dekking/wet/{CODE}", data=data, follow_redirects=False)


def _eigen():
    with database.session() as s:
        return list(s.scalars(select(Wettekst).where(Wettekst.eigen.is_(True))))


def test_lezen_knipt_artikelen_en_meldt_gaten_en_dubbele_nummers():
    v = eigen_wet.lees(TEKST)
    assert [a.nummer for a in v.artikelen] == ["1", "2", "4"]
    assert v.artikelen[0].opschrift == "Begripsbepaling" and v.artikelen[0].pad == "Hoofdstuk 1 Algemeen"
    assert v.gaten == ["3"] and v.dubbel == ["2"] and v.voor_de_eerste > 0
    assert [a.nummer for a in eigen_wet.lees("§ 929 Einigung\ntekst\n§ 930\nmeer").artikelen] == ["929", "930"]
    assert eigen_wet.lees("alleen lopende tekst").artikelen == []


def test_bestanden(tmp_path):
    assert "Artikel 1" in eigen_wet.tekst_uit_bestand("w.html", b"<html><head><title>x</title></head><body><p>Artikel 1</p><p>Tekst</p><script>nee()</script></body></html>")
    assert eigen_wet.tekst_uit_bestand("w.txt", "Artikel 1\nCafé".encode("latin-1")).endswith("Café")
    for naam, inhoud in (("w.exe", b"x"), ("w.pdf", b"geen pdf"), ("w.txt", b"a\x00b"), ("w.txt", b"x" * (eigen_wet.MAX_BYTES + 1))):
        with pytest.raises(eigen_wet.Fout):
            eigen_wet.tekst_uit_bestand(naam, inhoud)


def test_pdf_zonder_tekstlaag_wordt_geweigerd():
    from io import BytesIO

    from pypdf import PdfWriter

    w = PdfWriter()
    w.add_blank_page(200, 200)
    uit = BytesIO()
    w.write(uit)
    with pytest.raises(eigen_wet.Fout, match="tekstlaag"):
        eigen_wet.tekst_uit_bestand("scan.pdf", uit.getvalue())


def test_voorbeeld_bewaart_niets_en_opslaan_wel(client):
    r = _voeg_toe(client, actie="voorbeeld")
    assert r.status_code == 200 and "3 artikelen gevonden" in r.text and "Gaten in de nummering" in r.text and "Dubbele nummers" in r.text
    assert _eigen() == []
    r = _voeg_toe(client)
    assert r.status_code == 303
    [w] = _eigen()
    assert (w.stelsel_code, w.vrij, w.kern, w.aantal, w.voorbehoud) == (CODE, False, False, 3, "niet verspreiden")
    with database.session() as s:
        assert s.get(Stelsel, CODE) is not None
    assert "Testwet" in client.get(f"/stelsels/{CODE}/wet/{w.id}").text


def test_zonder_titel_of_artikelen_niet_bewaard(client):
    assert "Geef de wet een titel." in _voeg_toe(client, titel=" ").text
    assert "Er zijn geen artikelen gevonden." in _voeg_toe(client, tekst="geen kopregels").text
    assert _eigen() == []


def test_bestand_gaat_voor_op_geplakte_tekst(client):
    data = dict(titel="Uit bestand", taal="en", actie="opslaan", tekst="Artikel 9\nplak")
    r = client.post(f"/dekking/wet/{CODE}", data=data, files={"bestand": ("w.txt", b"Artikel 1\nuit bestand", "text/plain")}, follow_redirects=False)
    assert r.status_code == 303
    with database.session() as s:
        assert [a.nummer for a in s.scalars(select(Wettekst).where(Wettekst.eigen.is_(True))).one().artikelen] == ["1"]
    r = client.post(f"/dekking/wet/{CODE}", data=data, files={"bestand": ("w.exe", b"x", "application/octet-stream")})
    assert "Alleen txt, html of pdf met tekstlaag." in r.text and len(_eigen()) == 1


def test_corrigeren_en_verwijderen(client):
    _voeg_toe(client)
    [w] = _eigen()
    assert "Artikel 4 Na een gat" in client.get(f"/dekking/wet/{CODE}/{w.id}").text
    r = client.post(f"/dekking/wet/{CODE}/{w.id}", data=dict(titel="Nieuwe titel", taal="en", actie="opslaan", tekst="Artikel 1\neen\nArtikel 2\ntwee"), follow_redirects=False)
    assert r.status_code == 303
    with database.session() as s:
        w = s.get(Wettekst, w.id)
        assert (w.titel, w.aantal, [a.nummer for a in w.artikelen], w.eigen, w.vrij) == ("Nieuwe titel", 2, ["1", "2"], True, False)
    assert client.post(f"/dekking/wet/{CODE}/{w.id}/weg", follow_redirects=False).status_code == 303
    assert _eigen() == []
    assert client.post(f"/dekking/wet/{CODE}/{w.id}/weg").status_code == 404


def test_een_gewone_wet_is_geen_eigen_wet(client):
    with database.session() as s:
        gewone = s.scalars(select(Wettekst).where(Wettekst.eigen.is_(False))).first()
    if gewone is not None:
        assert client.get(f"/dekking/wet/{gewone.stelsel_code}/{gewone.id}").status_code == 404
        assert client.post(f"/dekking/wet/{gewone.stelsel_code}/{gewone.id}/weg").status_code == 404


def test_niet_vrije_wet_is_onzichtbaar_voor_anderen(client, lezer):  # noqa: F811
    _voeg_toe(client)
    [w] = _eigen()
    assert lezer.get(f"/stelsels/{CODE}/wet/{w.id}").status_code == 404
    assert lezer.get(f"/dekking/wet/{CODE}").status_code == 403
    assert lezer.post(f"/dekking/wet/{CODE}", data={"titel": "x", "tekst": "Artikel 1\nx", "actie": "opslaan"}).status_code == 403
    assert lezer.post(f"/dekking/wet/{CODE}/{w.id}/vrij", data={"vrij": 1}).status_code == 403
    assert lezer.post(f"/dekking/wet/{CODE}/{w.id}/weg").status_code == 403
    assert "Testwet" not in lezer.get(f"/zoeken?q={WOORD}").text and "Testwet" not in lezer.get(f"/stelsels/{CODE}/wetten").text
    with database.session() as s:
        assert s.get(Wettekst, w.id) is not None
        with verborgen.als(verborgen.voor_anderen()):
            assert zoeken.wetsartikelen(s, WOORD) == [] and s.get(Wettekst, w.id) is None
            assert CODE not in tellingen.per_stelsel(s)
        with verborgen.als(()):
            assert [wa.wettekst_id for wa, _f in zoeken.wetsartikelen(s, WOORD)] == [w.id]
    # Vrijgeven: nu ziet iedereen haar, en intrekken verbergt haar weer.
    client.post(f"/dekking/wet/{CODE}/{w.id}/vrij", data={"vrij": 1})
    assert lezer.get(f"/stelsels/{CODE}/wet/{w.id}").status_code == 200
    client.post(f"/dekking/wet/{CODE}/{w.id}/vrij", data={"vrij": 0})
    assert lezer.get(f"/stelsels/{CODE}/wet/{w.id}").status_code == 404


def test_dekking_toont_eigen_wetten_apart(client):
    _voeg_toe(client)
    html = client.get("/dekking").text
    assert "1 wet zelf toegevoegd" in html and f'href="/dekking/wet/{CODE}"' in html
    with database.session() as s:
        from synoptikon.services import dekking

        assert all(w.wet_id.startswith("eigen-") is False or w.wet_id not in (dekking.meet(s, CODE).ontbrekend or "") for w in s.scalars(select(Wettekst).where(Wettekst.eigen.is_(True))))
