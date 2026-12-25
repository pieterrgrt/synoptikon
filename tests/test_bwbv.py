"""BWBV-verdragen: `bwb.parse_verdrag` en `bulk.nl_verdragen` (elke taalversie als eigen Wettekst)."""
from pathlib import Path

import httpx
import pytest
from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bijwerken, bulk, bwb, ruimte, store
from synoptikon.models import Wettekst, ZonderTekst
from synoptikon.services.artikelen import citeer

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
        assert g.verdragnummer == "005132"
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


def test_dekking_nl_verdragen_als_extra_meting(monkeypatch, client):
    """NL-VDR staat naast NL (geen eigen stelselrij): taalversies tellen voor het verdrag zelf."""
    from synoptikon.models import Dekking, DekkingRegister
    from synoptikon.services import dekking

    gevraagd = {}

    def geldende(c=None, peildatum=None, soorten=bwb.SOORTEN, per_pagina=500):
        gevraagd["soorten"] = soorten
        return [bwb.Regeling("BWBV0009001", "Verdrag A", "verdrag", "2021-08-01", URL),
                bwb.Regeling("BWBV0009002", "Verdrag B", "verdrag", "2021-08-01", URL)]

    monkeypatch.setattr(bwb, "geldende", geldende)
    try:
        with database.session() as s:
            s.add_all([Wettekst(stelsel_code="NL", wet_id="BWBV0009001", titel="Verdrag A", versie="2021-08-01", taal="nl"),
                       Wettekst(stelsel_code="NL", wet_id="BWBV0009001.en", titel="Verdrag A", versie="2021-08-01", taal="en")])
            s.flush()
            r = dekking.meet(s, "NL-VDR")
            s.commit()
            assert gevraagd["soorten"] == ("verdrag",)
            assert (r.methode, r.bron, r.totaal, r.aanwezig, r.procent) == (
                "register", "BWB: geldende verdragen (BWBV-reeks)", 2, 1, 50.0)
            assert r.sleutel == "NL-VDR"
            assert s.get(Dekking, "NL-VDR") is None  # geen nepstelsel
            assert s.get(DekkingRegister, "NL-VDR") is r
        html = client.get("/dekking").text
        assert "Nederland · verdragen" in html and "1 / 2" in html
        with database.session() as s:
            assert "NL-VDR" in [getattr(d, "sleutel", None) for d in dekking.overzicht(s)]
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.wet_id.like("BWBV0009001%")))
            s.execute(delete(Wettekst).where(Wettekst.wet_id.like("BWBV0009002%")))
            s.commit()
            rij = s.get(DekkingRegister, "NL-VDR")
            if rij is not None:
                s.delete(rij)
                s.commit()


def test_meet_alles_neemt_nl_verdragen_mee(monkeypatch):
    from synoptikon.models import DekkingRegister
    from synoptikon.services import dekking

    monkeypatch.setitem(dekking.REGISTERS, "NL", lambda db: dekking.Meting("register", "test", {"BWBR0000001"}))
    monkeypatch.setitem(dekking.REGISTERS, "NL-VDR", lambda db: dekking.Meting("register", "test vdr", {"BWBV0009003"}))
    try:
        with database.session() as s:
            rijen = dekking.meet_alles(s, ["NL"], melder=lambda _: None)
        assert [getattr(r, "stelsel_code", None) or r.sleutel for r in rijen] == ["NL", "NL-VDR"]
        assert any(isinstance(r, DekkingRegister) for r in rijen)
    finally:
        with database.session() as s:
            rij = s.get(DekkingRegister, "NL-VDR")
            if rij is not None:
                s.delete(rij)
                s.commit()


def test_bwbv_partijentabel_en_import_idempotent(monkeypatch):
    from datetime import date

    from synoptikon.importers import bwbv
    from synoptikon.models import Partij

    rijen = bwbv.statustabel((FIX / "verdragenbank_partijen.html").read_bytes())
    per_code = {r.stelsel_code: r for r in rijen}
    assert set(per_code) == {"AL", "CL", "ME", "NL", None}
    assert (per_code["AL"].ondertekend, per_code["AL"].geratificeerd, per_code["AL"].in_werking) == (
        date(1995, 7, 13), date(1996, 10, 2), date(1996, 10, 2))
    assert (per_code["AL"].handeling, per_code["AL"].voorbehouden) == (
        "ratificatie",
        "31-03-2020\nAlbania informs the following:\nThe measures include a restriction of assembly.\n\n"
        "02-10-1996\nReservation under Article 57.\nfirst point\nsecond point")
    assert (per_code["CL"].handeling, per_code["CL"].voorbehouden) == ("toetreding", None)
    assert (per_code["ME"].ondertekend, per_code["ME"].handeling, per_code["ME"].voorbehouden) == (
        None, "opvolging", "voorbehoud")
    assert per_code["NL"].staat == "Nederlanden, het Koninkrijk der"
    assert per_code["NL"].handeling == "ratificatie"
    assert per_code["NL"].voorbehouden == "31-08-1954\nDeclaration on the Caribbean part."
    assert bwbv.verdragnummer_uit_xml((FIX / "bwbv_evrm.xml").read_bytes()) == "005132"

    def antwoord(req: httpx.Request) -> httpx.Response:
        if str(req.url) == bwbv.URL.format(nr="005132"):
            return httpx.Response(200, request=req, content=(FIX / "verdragenbank_partijen.html").read_bytes())
        return httpx.Response(404, request=req)

    monkeypatch.setattr(bwbv, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord), **kw))
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.wet_id.like("BWBV0009001%")))
        s.add_all([
            Wettekst(stelsel_code="NL", wet_id="BWBV0009001", titel="Testverdrag", versie="2021-08-01",
                     bron_url=URL, verdragnummer="005132", taal="nl", kern=False),
            Wettekst(stelsel_code="NL", wet_id="BWBV0009001.en", titel="Testverdrag", versie="2021-08-01",
                     bron_url=URL, verdragnummer="005132", taal="en", kern=False),
        ])
        s.commit()
    try:
        meldingen: list[str] = []
        with database.session() as s:
            r = bwbv.importeer_partijen(s, melding=meldingen.append)
        assert (r.bekeken, r.nieuw, r.bijgewerkt, r.verwijderd, r.overgeslagen, r.fouten) == (1, 8, 0, 0, 1, 0)
        assert meldingen == ["  1 partijregels zonder stelselcode overgeslagen (1 namen)"]
        with database.session() as s:
            for wid in ("BWBV0009001", "BWBV0009001.en"):
                w = s.scalar(select(Wettekst).where(Wettekst.wet_id == wid))
                assert {p.stelsel_code for p in w.partijen} == {"AL", "CL", "ME", "NL"}
                al = next(p for p in w.partijen if p.stelsel_code == "AL")
                assert (al.ondertekend, al.geratificeerd, al.in_werking, al.handeling, al.voorbehouden) == (
                    date(1995, 7, 13), date(1996, 10, 2), date(1996, 10, 2), "ratificatie",
                    per_code["AL"].voorbehouden)
                assert al.bron_url == bwbv.URL.format(nr="005132")
            w = s.scalar(select(Wettekst).where(Wettekst.wet_id == "BWBV0009001"))
            s.add(Partij(wettekst_id=w.id, stelsel_code="ZZ"))
            s.commit()
        with database.session() as s:
            r = bwbv.importeer_partijen(s, melding=lambda _: None)
        assert (r.nieuw, r.bijgewerkt, r.verwijderd, r.overgeslagen, r.fouten) == (0, 0, 1, 1, 0)
        with database.session() as s:
            r = bwbv.importeer_partijen(s, melding=lambda _: None)
        assert (r.nieuw, r.bijgewerkt, r.verwijderd, r.overgeslagen, r.fouten) == (0, 0, 0, 1, 0)
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.wet_id.like("BWBV0009001%")))
            s.commit()


def test_bwbv_vult_verdragnummer_uit_de_toestand_xml(monkeypatch):
    from synoptikon.importers import bwbv

    xml = "https://repository.officiele-overheidspublicaties.nl/bwb/BWBV0009002/2021-08-01_0/xml/BWBV0009002_2021-08-01_0.xml"
    gevraagd: list[str] = []

    def antwoord(req: httpx.Request) -> httpx.Response:
        gevraagd.append(str(req.url))
        if str(req.url) == xml:
            return httpx.Response(200, request=req, content=(FIX / "bwbv_evrm.xml").read_bytes())
        if str(req.url) == bwbv.URL.format(nr="005132"):
            return httpx.Response(200, request=req, content=(FIX / "verdragenbank_partijen.html").read_bytes())
        return httpx.Response(404, request=req)

    monkeypatch.setattr(bwbv, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord), **kw))
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.wet_id.like("BWBV0009002%")))
        s.add(Wettekst(stelsel_code="NL", wet_id="BWBV0009002", titel="Oud verdrag", versie="2021-08-01",
                       bron_url=xml, taal="nl", kern=False))
        s.commit()
    try:
        with database.session() as s:
            r = bwbv.importeer_partijen(s, melding=lambda _: None)
        assert (r.bekeken, r.nieuw, r.fouten) == (1, 4, 0)
        assert gevraagd.count(xml) == 1
        with database.session() as s:
            w = s.scalar(select(Wettekst).where(Wettekst.wet_id == "BWBV0009002"))
            assert w.verdragnummer == "005132"
            assert {p.stelsel_code for p in w.partijen} == {"AL", "CL", "ME", "NL"}
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.wet_id.like("BWBV0009002%")))
            s.commit()


def test_partijen_met_voorbehoud_op_de_verdragspagina(client):
    """Tekst staat uitklapbaar (dicht) onder de staat; zonder leesbaar blok blijft alleen de aanduiding over."""
    from synoptikon.models import Partij, WettekstArtikel

    with database.session() as s:
        w = Wettekst(stelsel_code="NL", wet_id="BWBV0009003", titel="Testverdrag voorbehouden", versie="2021-08-01",
                     taal="nl", kern=False)
        w.artikelen = [WettekstArtikel(nummer="1", tekst="Eerste artikel.", volgorde=1)]
        w.partijen = [
            Partij(stelsel_code="AL", voorbehouden="31-03-2020\nEerste alinea.\n\n02-10-1996\nTweede alinea.",
                   bron_url="https://verdragenbank.overheid.nl/nl/Verdrag/Details/005132_p.html"),
            Partij(stelsel_code="ME", voorbehouden="voorbehoud"),
            Partij(stelsel_code="CL"),
        ]
        s.add(w)
        s.commit()
        wid = w.id
    try:
        tekst = client.get(f"/wetteksten/{wid}").text
        assert tekst.count('class="voorbehoud-rij"') == 1 and "<details open" not in tekst.split('id="partijen"')[1][:4000]
        assert "Voorbehouden, verklaringen en bezwaren" in tekst
        assert "31-03-2020\nEerste alinea.\n\n02-10-1996\nTweede alinea." in tekst
        assert tekst.count("(voorbehoud)") == 1
    finally:
        with database.session() as s:
            s.delete(s.get(Wettekst, wid))
            s.commit()


def test_bwbv_verdragspagina_zonder_partijentabel_is_geen_fout(monkeypatch):
    from synoptikon.importers import bwbv
    from synoptikon.models import Partij

    pagina = b'<html><body><div id="verdrag-tekst"><table id="koninkrijktabel"></table></div></body></html>'
    c = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, request=req, content=pagina)))
    with database.session() as s:
        w = Wettekst(stelsel_code="NL", wet_id="BWBV0009005", titel="Bilateraal verdrag", versie="2021-08-01",
                     verdragnummer="009005", taal="nl", kern=False)
        w.partijen = [Partij(stelsel_code="ZZ")]
        s.add(w)
        s.commit()
    try:
        with database.session() as s:
            r = bwbv.importeer_partijen(s, c=c, wet_ids={"BWBV0009005"}, melding=lambda _: None)
        assert (r.bekeken, r.nieuw, r.verwijderd, r.fouten) == (1, 0, 0, 0)
        with database.session() as s:
            w = s.scalar(select(Wettekst).where(Wettekst.wet_id == "BWBV0009005"))
            assert [p.stelsel_code for p in w.partijen] == ["ZZ"]
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.wet_id == "BWBV0009005"))
            s.commit()


def _nota(*teksten: str) -> bytes:
    """Een notawisseling zoals in het BWB: geen artikelen, wel nota's met tussenkoppen, alinea's en lijsten."""
    nota = ('<verdragtekst><kop><label>Nr.</label><nr>I</nr></kop><vrije-tekst><tekst><tussenkop>The Hague</tussenkop><al/>'
            '<al>{}</al><lijst><li><li.nr>1.</li.nr><al>First understanding.</al></li></lijst></tekst></vrije-tekst></verdragtekst>')
    return ('<toestand inwerkingtreding="1991-07-11"><wetgeving><citeertitel>Notawisseling</citeertitel>'
            + "".join(f'<verdrag tekst="authentiek" xml:lang="en">{nota.format(t) if t else "<verdragtekst><vrije-tekst><tekst><al><redactie>Zie Trb.</redactie></al></tekst></vrije-tekst></verdragtekst>"}</verdrag>'
                      for t in teksten) + "</wetgeving></toestand>").encode()


def test_verdrag_zonder_artikelen_wordt_een_teksteenheid():
    [(taal, _, g)] = bwb.parse_verdrag(_nota("The Ministry presents its compliments."), "BWBV0001046")
    [a] = g.artikelen
    assert (taal, a.nummer) == ("en", "BWBV0001046")
    assert a.tekst == "Nr. I\n\nThe Hague\n\nThe Ministry presents its compliments.\n\n1. First understanding."
    assert citeer("NL", a.nummer) == "BWBV0001046"  # geen "art." en geen wetboek erachter
    alleen_redactie = bwb.parse_verdrag(b'<toestand><verdrag><verdragtekst><al><redactie>Zie Trb.</redactie></al></verdragtekst></verdrag></toestand>', "BWBV0000001")
    assert alleen_redactie[0][2].artikelen == []


def test_verdrag_zonder_tekst_niet_elke_nacht_opnieuw(schoon, monkeypatch):
    opgehaald, inhoud = [], {"xml": _nota(""), "versie": "1991-07-11"}
    monkeypatch.setattr(bwb, "geldende", lambda c=None, soorten=bwb.SOORTEN: [
        bwb.Regeling("BWBV0001046", "Notawisseling", "verdrag", inhoud["versie"], URL)])

    class NepClient:
        def get(self, link):
            opgehaald.append(link)
            return httpx.Response(200, request=httpx.Request("GET", link), content=inhoud["xml"])

        def close(self):
            pass

    monkeypatch.setattr(bijwerken.http, "client", lambda **kw: NepClient())
    monkeypatch.setattr(ruimte, "controleer", lambda: None)

    def ronde():
        return bijwerken.Ronde(database.session_factory(), bronnen=["nl-verdragen"], melder=lambda t: None).draai()

    ronde()
    with database.session() as s:
        assert "geen tekst" in s.get(ZonderTekst, ("NL", "BWBV0001046")).titel
    ronde()
    assert len(opgehaald) == 1
    inhoud.update(xml=_nota("Now with text."), versie="2999-01-01")
    assert ronde()[0].nieuw == 1
    with database.session() as s:
        assert s.get(ZonderTekst, ("NL", "BWBV0001046")) is None


def test_teksteenheid_op_de_paginas(client, schoon):
    [(_, _, g)] = bwb.parse_verdrag(_nota("The Ministry presents its compliments."), "BWBV0001046")
    g.wet_id = "BWBV0001046.en"
    with database.session() as s:
        w = store.sla_op(s, "NL", g, wet=None, taal="en", kern=False, vervang=True)
        s.commit()
        wid = w.id
    try:
        for adres in (f"/wetteksten/{wid}", f"/stelsels/NL/wet/{wid}", "/artikelen/NL/BWBV0001046"):
            r = client.get(adres)
            assert r.status_code == 200 and "presents its compliments" in r.text, adres
            assert "art. BWBV" not in r.text, adres
    finally:
        with database.session() as s:
            s.delete(s.get(Wettekst, wid))
            s.commit()


def test_teksteenheid_met_geneste_lijst_en_tabel():
    xml = (b'<toestand><verdrag xml:lang="nl"><verdragtekst><vrije-tekst><tekst><al>De partijen:</al><lijst><li><li.nr>a.</li.nr>'
           b'<al>leveren</al><lijst><li><li.nr>1\xc2\xb0</li.nr><al>graan;</al></li></lijst></li></lijst><table><tgroup><tbody>'
           b'<row><entry><al>Graan</al></entry><entry><al>10 ton</al></entry></row></tbody></tgroup></table></tekst></vrije-tekst>'
           b'</verdragtekst></verdrag></toestand>')
    [(_, _, g)] = bwb.parse_verdrag(xml, "BWBV0000002")
    assert g.artikelen[0].tekst == "De partijen:\n\na. leveren\n1\u00b0 graan;\n\nGraan | 10 ton"


def test_verdrag_zonder_nederlandse_versie_niet_elke_nacht_opnieuw(schoon, monkeypatch):
    opgehaald = []
    monkeypatch.setattr(bwb, "geldende", lambda c=None, soorten=bwb.SOORTEN: [
        bwb.Regeling("BWBV0000003", "Notawisseling", "verdrag", "1991-07-11", URL)])

    class NepClient:
        def get(self, link):
            opgehaald.append(link)
            return httpx.Response(200, request=httpx.Request("GET", link), content=_nota("Only in English."))

        def close(self):
            pass

    monkeypatch.setattr(bijwerken.http, "client", lambda **kw: NepClient())
    monkeypatch.setattr(ruimte, "controleer", lambda: None)

    def ronde():
        bijwerken.Ronde(database.session_factory(), bronnen=["nl-verdragen"], melder=lambda t: None).draai()

    try:
        ronde()
        with database.session() as s:
            w = s.scalars(select(Wettekst).where(Wettekst.wet_id == "BWBV0000003.en")).one()
            w.gecontroleerd = bwb.LEZER_SINDS
            s.commit()
        ronde()
        assert len(opgehaald) == 1
        with database.session() as s:
            w = s.scalars(select(Wettekst).where(Wettekst.wet_id == "BWBV0000003.en")).one()
            assert w.gecontroleerd > bwb.LEZER_SINDS  # als gecontroleerd gemarkeerd, ook met achtervoegsel
    finally:
        with database.session() as s:
            for w in s.scalars(select(Wettekst).where(Wettekst.wet_id.like("BWBV0000003%"))):
                s.delete(w)
            s.commit()


def test_bwbv_staatsnamen_eu_en_speciale_gebieden():
    from synoptikon.importers import bwbv

    verwacht = {"EU (Europese Unie)": "EU", "Saudi-Arabië": "SA", "Kirgistan": "KG",
                "Hongkong, Speciale Administratieve Regio": "HK", "Macau, Speciale Administratieve Regio": "MO"}
    for naam, c in verwacht.items():
        assert bwbv.code(naam) == c
    assert bwbv.code("Niue") is None
