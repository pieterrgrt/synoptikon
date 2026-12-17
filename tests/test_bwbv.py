"""BWBV-verdragen: `bwb.parse_verdrag` en `bulk.nl_verdragen` (elke taalversie als eigen Wettekst)."""
from pathlib import Path

import httpx
import pytest
from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bulk, bwb
from synoptikon.models import Wettekst

FIX = Path(__file__).parent / "fixtures"
URL = "https://repository.officiele-overheidspublicaties.nl/bwb/BWBV0001000/2021-08-01_0/xml/BWBV0001000_2021-08-01_0.xml"

SRU = f"""<?xml version="1.0"?>
<sru:searchRetrieveResponse xmlns:sru="http://docs.oasis-open.org/ns/search-ws/sruResponse"
  xmlns:dcterms="http://purl.org/dc/terms/" xmlns:overheidbwb="http://standaarden.overheid.nl/bwb/terms/">
 <sru:numberOfRecords>1</sru:numberOfRecords>
 <sru:records><sru:record><sru:recordData><gzd><originalData><overheidbwb:meta>
  <dcterms:identifier>BWBV0001000</dcterms:identifier>
  <dcterms:title>Verdrag tot bescherming van de rechten van de mens en de fundamentele vrijheden</dcterms:title>
  <dcterms:type>verdrag</dcterms:type></overheidbwb:meta></originalData><enrichedData>
  <overheidbwb:geldigheidsperiode_startdatum>2021-08-01</overheidbwb:geldigheidsperiode_startdatum>
  <overheidbwb:locatie_toestand>{URL}</overheidbwb:locatie_toestand>
 </enrichedData></gzd></sru:recordData></sru:record></sru:records>
</sru:searchRetrieveResponse>""".encode()


def test_parse_verdrag():
    versies = bwb.parse_verdrag((FIX / "bwbv_evrm.xml").read_bytes(), "BWBV0001000", URL)
    assert [(taal, soort) for taal, soort, _ in versies] == [("en", "authentiek"), ("nl", "vertaling")]
    per_taal = {taal: g for taal, _, g in versies}
    for g in per_taal.values():
        assert g.wet_id == "BWBV0001000"
        assert g.titel == "Verdrag tot bescherming van de rechten van de mens en de fundamentele vrijheden"
        assert g.versie == "2021-08-01"
        assert [a.nummer for a in g.artikelen] == ["1", "2", "3"]
    en = {a.nummer: a for a in per_taal["en"].artikelen}
    nl = {a.nummer: a for a in per_taal["nl"].artikelen}
    assert "torture" in en["3"].tekst
    assert "foltering" in nl["3"].tekst
    assert en["1"].tekst.startswith("The High Contracting Parties")
    assert nl["1"].tekst.startswith("De Hoge Verdragsluitende Partijen")


def test_parse_verdrag_zonder_verdrag_elementen():
    xml = (FIX / "bwb_boek3.xml").read_bytes()
    versies = bwb.parse_verdrag(xml, "BWBR0005291")
    assert len(versies) == 1
    taal, soort, g = versies[0]
    assert (taal, soort) == ("nl", "authentiek")
    assert g.titel == "Burgerlijk Wetboek Boek 3"
    assert [a.nummer for a in g.artikelen] == ["3:84", "3:85", "3:90"]


@pytest.fixture
def schoon():
    yield
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.wet_id.like("BWBV0001000%")))
        s.commit()


def test_nl_verdragen_bulk(monkeypatch, schoon):
    verzoeken: list[str] = []

    def antwoord(req: httpx.Request) -> httpx.Response:
        verzoeken.append(str(req.url))
        if req.url.host == "zoekservice.overheid.nl":
            return httpx.Response(200, request=req, content=SRU)
        if str(req.url) == URL:
            return httpx.Response(200, request=req, content=(FIX / "bwbv_evrm.xml").read_bytes())
        return httpx.Response(404, request=req)

    def maak_client(**kw):
        return httpx.Client(transport=httpx.MockTransport(antwoord), **kw)

    monkeypatch.setattr(bwb, "client", maak_client)
    monkeypatch.setattr(bulk, "client", maak_client)
    fabriek = database.session_factory()

    tel = bulk.nl_verdragen(fabriek, parallel=1, melder=lambda _: None)
    assert tel == {"nieuw": 1, "overgeslagen": 0, "fout": 0}
    with database.session() as s:
        per_id = {w.wet_id: w for w in s.scalars(
            select(Wettekst).where(Wettekst.stelsel_code == "NL", Wettekst.wet_id.like("BWBV0001000%")))}
    assert set(per_id) == {"BWBV0001000", "BWBV0001000.en"}
    assert per_id["BWBV0001000"].taal == "nl"
    assert per_id["BWBV0001000.en"].taal == "en"
    assert all(w.kern is False for w in per_id.values())
    assert all(w.versie == "2021-08-01" for w in per_id.values())
    assert verzoeken.count(URL) == 1

    # Tweede run: niets nieuws, de toestand-XML wordt niet opnieuw opgehaald.
    tel = bulk.nl_verdragen(fabriek, parallel=1, melder=lambda _: None)
    assert tel["nieuw"] == 0
    assert verzoeken.count(URL) == 1
    with database.session() as s:
        assert len(s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "NL", Wettekst.wet_id.like("BWBV0001000%"))).all()) == 2
