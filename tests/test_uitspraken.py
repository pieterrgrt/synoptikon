"""Uitspraken: verwijzingen herkennen, citatienetwerk en de import uit data.rechtspraak.nl."""
from pathlib import Path

import httpx

from synoptikon.db import session
from synoptikon.importers import rechtspraak_nl
from synoptikon.models import Gerecht, Uitspraak, Verwijzing
from synoptikon.services import gerechten, uitspraken

FIX = Path(__file__).parent / "fixtures" / "rechtspraak_hr_2026_2109.xml"


def test_citaties_van_uitspraken():
    t = ("Zie HR 1 januari 2020, ECLI:NL:HR:2020:1, en [2020] UKSC 12; ook Brown v Board, 347 U.S. 483 (1954), "
         "123 F.3d 456 en zaak C-26/62 (Van Gend & Loos). Nogmaals ECLI:NL:HR:2020:1.")
    assert uitspraken.uitspraak_citaties(t) == ["ECLI:NL:HR:2020:1", "[2020] UKSC 12", "347 U.S. 483", "123 F.3d 456", "C-26/62"]
    assert uitspraken.uitspraak_citaties("[2019] EWCA Civ 123 en [2018] EWHC 456 (Ch)") == ["[2019] EWCA Civ 123", "[2018] EWHC 456 (Ch)"]


def test_gerecht_uit_ecli():
    assert gerechten.uit_ecli("ECLI:NL:HR:2026:2109") == "NL-HR"
    assert gerechten.uit_ecli("ECLI:NL:GHSHE:2023:2778") == "NL-HOF"
    assert gerechten.uit_ecli("ECLI:NL:RBAMS:2022:1") == "NL-RB"
    assert gerechten.uit_ecli("ECLI:EU:C:1963:1") == "EU-HVJ"
    assert gerechten.uit_ecli("geen") is None


def test_lees_uitspraak_hoge_raad():
    g = rechtspraak_nl.lees(FIX.read_bytes())
    assert g.ecli == "ECLI:NL:HR:2026:2109" and g.instantie == "Hoge Raad"
    assert g.datum.isoformat() == "2026-12-11"
    assert "ECLI:NL:GHSHE:2023:2778" in g.relaties and "ECLI:NL:PHR:2025:1336" in g.relaties
    assert g.samenvatting and g.tekst and len(g.tekst) > 2000
    assert rechtspraak_nl.citatie(g, "NL-HR") == "HR 11 december 2026, ECLI:NL:HR:2026:2109"


def _transport():
    feed = (b'<feed xmlns="http://www.w3.org/2005/Atom"><subtitle>Aantal gevonden ECLI\'s: 51476</subtitle>'
            b'<entry><id>ECLI:NL:HR:2026:2109</id></entry></feed>')

    def h(req: httpx.Request):
        if req.url.path.endswith("/zoeken"):
            return httpx.Response(200, content=feed)
        return httpx.Response(200, content=FIX.read_bytes())
    return httpx.MockTransport(h)


def test_import_en_netwerk(client):
    with session() as s:
        # Een eerdere uitspraak die de HR-uitspraak citeert, vóór die er is: wordt bij de import alsnog gekoppeld.
        gerechten.zorg(s)
        oud = Uitspraak(stelsel_code="NL", gerecht_code="NL-HR", bron_id="ECLI:NL:HR:2027:1", citatie="HR 2027/1")
        s.add(oud)
        s.flush()
        uitspraken.bewaar_verwijzingen(s, oud, uitspraken.verwijzingen_van("Zie ECLI:NL:HR:2026:2109.", "NL"))
        s.commit()
        with httpx.Client(transport=_transport()) as c:
            r = rechtspraak_nl.importeer(s, "HR", limiet=5, c=c, melding=lambda m: None)
        assert (r.totaal_bron, r.nieuw, r.fouten) == (51476, 1, 0)
        u = s.query(Uitspraak).filter_by(bron_id="ECLI:NL:HR:2026:2109").one()
        assert u.gerecht_code == "NL-HR" and s.get(Gerecht, "NL-HR").niveau == 1
        n = uitspraken.netwerk(s, u)
        assert "ECLI:NL:GHSHE:2023:2778" in [c for c, _ in n.verwijst_naar]
        assert [d.id for d in n.geciteerd_door] == [oud.id]
        assert any(v.soort == "wet" for v in s.query(Verwijzing).filter_by(van_id=u.id))
        # Tweede keer: al aanwezig.
        with httpx.Client(transport=_transport()) as c:
            assert rechtspraak_nl.importeer(s, "HR", c=c, melding=lambda m: None).overgeslagen == 1
        uid = u.id
    html = client.get(f"/uitspraken/{uid}").text
    assert "HR 11 december 2026" in html and "HR 2027/1" in html and "ECLI:NL:GHSHE:2023:2778" in html
    lijst = client.get("/uitspraken?q=2109").text
    assert f"/uitspraken/{uid}" in lijst
    assert client.get("/uitspraken/999999").status_code == 404
