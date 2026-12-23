"""CH: Fedlex en de dekkingsmeting tegen de geldende Bundesgesetze."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx
import pytest

from synoptikon.config import settings
from synoptikon.db import session
from synoptikon.importers import fedlex
from synoptikon.models import Antwoord, AntwoordBron, Bron, Leerlijst, Profiel, Vraag, Wettekst, WettekstArtikel
from synoptikon.services import dekking, doorsnede
from synoptikon.services.wetboek import FEDLEX_VOORBEHOUD, peil

FIX = Path(__file__).parent / "fixtures"


def test_geldende_bundesgesetze_uit_sparql_json():
    antwoord = json.loads((FIX / "fedlex_bundesgesetze.json").read_text())
    assert fedlex.geldende_bundesgesetze(lambda: antwoord) == {
        "eli/cc/24/233_245_233",
        "eli/cc/27/317_321_377",
        "eli/cc/1988/1776_1776_1776",
        "eli/cc/1999/404",
    }


def test_dekking_ch_tegen_register(monkeypatch):
    monkeypatch.setattr(fedlex, "geldende_bundesgesetze", lambda: {"eli/cc/24/233_245_233", "eli/cc/1999/404"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"eli/cc/24/233_245_233"})
    with session() as s:
        r = dekking.meet(s, "CH")
        assert r.methode == "register"
        assert r.bron == "Fedlex SR: geldende Bundesgesetze en de Bundesverfassung"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["eli/cc/1999/404"]
        s.rollback()


def test_zgb_telt_als_aanwezig_bij_wettekst(monkeypatch):
    monkeypatch.setattr(fedlex, "geldende_bundesgesetze", lambda: {"eli/cc/24/233_245_233"})
    with session() as s:
        s.add(Wettekst(wet_id="eli/cc/24/233_245_233", stelsel_code="CH", titel="ZGB", versie="2026-07-01",
                       grootte=6, bron_url="https://www.fedlex.admin.ch/eli/cc/24/233_245_233/de"))
        s.flush()
        r = dekking.meet(s, "CH")
        assert (r.totaal, r.aanwezig) == (1, 1)
        s.rollback()


def test_haal_op_nooit_uit_filestore_van_data_admin(monkeypatch):
    """robots.txt van fedlex.data.admin.ch sluit /filestore/* uit (#305): het bestand komt van www.fedlex.admin.ch."""
    gezien = []
    pad = "/filestore/fedlex.data.admin.ch/eli/cc/24/233_245_233/20260101/de/xml/x.xml"

    def antwoord(verzoek):
        gezien.append(str(verzoek.url))
        if verzoek.method == "POST":
            return httpx.Response(200, json={"results": {"bindings": [
                {"d": {"value": "2026-01-01"}, "f": {"value": "https://fedlex.data.admin.ch" + pad}}]}})
        return httpx.Response(200, content=(FIX / "fedlex_zgb.xml").read_bytes())

    monkeypatch.setattr(fedlex, "client", lambda **k: httpx.Client(transport=httpx.MockTransport(antwoord)))
    g = fedlex.haal_op("cc/24/233_245_233")
    assert g.artikelen and g.versie == "2026-01-01"
    assert gezien == [fedlex.SPARQL, "https://www.fedlex.admin.ch" + pad]


def test_haal_op_weigert_onbekend_adres():
    with pytest.raises(ValueError):
        fedlex._via_web("https://elders.example/filestore/x.xml")


def test_fedlex_voorbehoud_bij_de_wettekst():
    w = Wettekst(stelsel_code="CH", versie="2026-07-01", bron_url="https://www.fedlex.admin.ch/eli/cc/24/233_245_233/de")
    assert FEDLEX_VOORBEHOUD in peil(w)
    w.bron_url = "https://www.gesetze-im-internet.de/bgb/"
    assert FEDLEX_VOORBEHOUD not in peil(w)
    assert FEDLEX_VOORBEHOUD in peil(Wettekst(stelsel_code="CH", versie="2026-07-01")), "ingelezen uit een lokaal bestand"
    assert FEDLEX_VOORBEHOUD not in peil(Wettekst(stelsel_code="DE", versie="2026-07-01"))


def test_fedlex_voorbehoud_op_elke_pagina(client):
    """In de voettekst van base.html, zodat ook zoekfragmenten, thema's en vergelijkingskolommen eronder vallen."""
    for pad in ("/", "/opzoeken?q=ZGB", "/vragen/eigendomsoverdracht-roerende-zaken", "/artikelen", "/bronnen"):
        assert FEDLEX_VOORBEHOUD in client.get(pad).text, pad


def test_regeleinde_in_de_titel_wordt_een_spatie():
    el = ET.fromstring(f'<docTitle xmlns="{fedlex.A[1:-1]}">Bundesgesetz<br/>betreffend <br/>den Kauf</docTitle>')
    assert fedlex._tekst(el) == "Bundesgesetz betreffend den Kauf"


TOKEN = "f" * 32


@pytest.fixture
def zwitsers_artikel():
    """Art. 714 ZGB in de database (los van de seed), daarna weer weg."""
    with session() as s:
        w = Wettekst(stelsel_code="CH", wet_id="test-zgb-voorbehoud", titel="Zivilgesetzbuch", versie="2026-07-01",
                     bron_url="https://www.fedlex.admin.ch/eli/cc/24/233_245_233/de")
        s.add(w)
        s.flush()
        s.add(WettekstArtikel(wettekst_id=w.id, nummer="714", opschrift="Übergang", tekst="Zur Übertragung des Fahrniseigentums bedarf es des Überganges des Besitzes.", volgorde=0))
        wid = w.id
    yield
    with session() as s:
        s.query(WettekstArtikel).filter_by(wettekst_id=wid).delete()
        s.delete(s.get(Wettekst, wid))


def test_voorbehoud_op_kaarten_export_en_koppeling(client, anoniem, zwitsers_artikel, monkeypatch):
    """Kaarten verlaten de app (Wunderkammer, Markdown): de vermelding staat op de kaart zelf."""
    monkeypatch.setattr(settings, "wk_token", TOKEN)
    client.post("/leren/nieuw", data={"lijst": "nieuw", "nieuwe_lijst": "Fedlex-proef", "stelsel": "CH", "nummer": "714", "soort": ["artikel", "kern"]})
    client.post("/leren/nieuw", data={"lijst": "nieuw", "nieuwe_lijst": "Zonder Zwitsers", "stelsel": "DE", "nummer": "929", "soort": "artikel"})
    with session() as s:
        ch, de = (s.query(Leerlijst).filter_by(naam=n).one() for n in ("Fedlex-proef", "Zonder Zwitsers"))
        ids, uids = (ch.id, de.id), {k.uid for k in ch.kaarten}
        ch.naar_wk = True
        s.get(Profiel, ch.profiel_id).wunderkammer = True
    assert client.get(f"/leren/{ids[0]}/export.md").text.count(FEDLEX_VOORBEHOUD) == 2
    assert FEDLEX_VOORBEHOUD not in client.get(f"/leren/{ids[1]}/export.md").text
    kop = {"Authorization": f"Bearer {TOKEN}"}
    kaarten = [k for k in anoniem.get("/api/wk/kaarten", headers=kop).json()["kaarten"] if k["uid"] in uids]
    assert len(kaarten) == 2 and all(FEDLEX_VOORBEHOUD in k["achter"] for k in kaarten)
    art = anoniem.post("/api/wk/artikelen", headers=kop, json={"refs": [{"stelsel": "CH", "nummer": "714"}]}).json()["artikelen"]
    assert [a["voorbehoud"] for a in art] == [FEDLEX_VOORBEHOUD]


@pytest.fixture
def zwitserse_bron():
    """Een Zwitsers antwoord met een wetsbron; de seed heeft er geen."""
    with session() as s:
        v = s.query(Vraag).filter_by(slug="eigendomsoverdracht-roerende-zaken").one()
        a = Antwoord(vraag_id=v.id, stelsel_code="CH", kern="Kausalitätsprinzip")
        s.add(a)
        b = Bron(stelsel_code="CH", soort="wet", taal="de", titel="ZGB", citeertitel="Art. 714 ZGB", tekst="Zur Übertragung bedarf es des Besitzes.")
        s.add(b)
        s.flush()
        s.add(AntwoordBron(antwoord_id=a.id, bron_id=b.id))
        aid, bid = a.id, b.id
    yield
    with session() as s:
        s.delete(s.get(Antwoord, aid))
        s.flush()
        s.delete(s.get(Bron, bid))


def test_voorbehoud_op_export_en_afdruk(client, zwitserse_bron):
    slug = "/vragen/eigendomsoverdracht-roerende-zaken"
    for pad in ("/export.md", "/print", "/synopsisblad?stelsels=NL,CH"):
        r = client.get(slug + pad)
        assert r.status_code == 200 and FEDLEX_VOORBEHOUD in r.text, pad
    assert FEDLEX_VOORBEHOUD not in client.get(slug + "/synopsisblad?stelsels=NL,DE").text


def test_voorbehoud_op_de_wachtlijst(anoniem, monkeypatch):
    """Die pagina is openbaar en heeft een eigen voettekst; de doorsnede toont er Zwitserse wettekst."""
    def huis(code):
        wb = doorsnede.WETBOEKEN[code]
        lagen = [doorsnede.Verdieping(naam, soort, [1], 0 if n == 0 else -1) for n, (_b, naam, soort) in enumerate(wb.lagen)]
        return doorsnede.Huis(code, wb, lagen, wb.nummer, "")

    for codes, verwacht in ((("NL", "DE"), False), (("NL", "CH"), True)):
        monkeypatch.setattr(doorsnede, "huizen", lambda db, codes=codes: [huis(c) for c in codes])
        assert (FEDLEX_VOORBEHOUD in anoniem.get("/wachtlijst").text) is verwacht, codes
