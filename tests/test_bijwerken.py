"""`synoptikon bijwerken`, de beleefde HTTP-client en het logboek op /wetteksten. Geen netwerk."""
from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy import delete, select, update

from synoptikon import db as database
from synoptikon.importers import Artikel, Geparseerd, bijwerken, bwb, http, legi, ruimte, store
from synoptikon.models import Bijwerking, Systematiek, Wettekst, ZonderTekst
from synoptikon.services import wetboek


def _g(wet_id="TEST-1", versie="2026-01-01", tekst="Oude tekst."):
    return Geparseerd(wet_id=wet_id, titel="Testwet", versie=versie, bron_url=None,
                      artikelen=[Artikel("1", tekst, "Eerste"), Artikel("2", "Tweede artikel.")])


@pytest.fixture
def schoon():
    yield
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.wet_id.like("TEST-%")))
        s.execute(delete(ZonderTekst).where(ZonderTekst.wet_id.like("TEST-%")))
        s.execute(delete(Bijwerking))
        s.commit()


def test_deel_is_vast_en_dekt_alles():
    sleutels = [f"DE:wet{i}" for i in range(700)]
    delen = [bijwerken.deel_van(k, 7) for k in sleutels]
    assert delen == [bijwerken.deel_van(k, 7) for k in sleutels]
    assert set(delen) == set(range(1, 8))
    assert all(60 < delen.count(d) < 140 for d in range(1, 8))  # ongeveer gelijk verdeeld
    assert bijwerken.lees_deel("3/7") == (3, 7)
    assert bijwerken.lees_deel(None) is None
    with pytest.raises(ValueError):
        bijwerken.lees_deel("8/7")


def test_vergelijk_slaat_alleen_echte_wijzigingen_op(schoon):
    with database.session() as s:
        uit, w = bijwerken.vergelijk(s, "DE", _g(), None, None, kern=False, historie=False)
        s.commit()
        assert uit == "nieuw" and w.hash and w.aantal == 2
        eerste = w.id
        # Zelfde artikelen, andere versie: niets opslaan, alleen gecontroleerd.
        uit, w = bijwerken.vergelijk(s, "DE", _g(versie="2026-02-01"), None, w, kern=False, historie=False)
        assert uit == "ongewijzigd" and w.versie == "2026-01-01" and w.gecontroleerd
        # Bulk: in place.
        uit, w = bijwerken.vergelijk(s, "DE", _g(versie="2026-03-01", tekst="Nieuwe tekst."), None, w, kern=False, historie=False)
        s.commit()
        assert uit == "gewijzigd" and w.id == eerste and w.versie == "2026-03-01"
        # Register: een nieuwe stand wordt een nieuwe rij, de oude blijft.
        uit, w2 = bijwerken.vergelijk(s, "DE", _g(versie="2026-04-01", tekst="Nog nieuwer."), None, w, kern=False, historie=True)
        s.commit()
        assert uit == "gewijzigd" and w2.id != eerste
        assert len(s.scalars(select(Wettekst).where(Wettekst.wet_id == "TEST-1")).all()) == 2


def test_ronde_met_deel_limiet_en_logboek(schoon, monkeypatch):
    gehaald = []

    def bron(r):
        for i in range(30):
            wid = f"TEST-{i}"
            yield bijwerken.Taak(sleutel=f"DE:{wid}", stelsel="DE", wet_id=wid,
                                 ophalen=lambda wid=wid: (gehaald.append(wid), _g(wet_id=wid))[1])

    monkeypatch.setitem(bijwerken.BRON_TAKEN, "de", bron)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    r = bijwerken.Ronde(database.session_factory(), bronnen=["de"], deel=(2, 3), melder=lambda t: None)
    t = r.draai()[0]
    verwacht = [f"TEST-{i}" for i in range(30) if bijwerken.deel_van(f"DE:TEST-{i}", 3) == 2]
    assert gehaald == verwacht and t.nieuw == len(verwacht) and t.fouten == 0
    # Tweede keer: niets veranderd.
    t = bijwerken.Ronde(database.session_factory(), bronnen=["de"], deel=(2, 3), melder=lambda t: None).draai()[0]
    assert t.nieuw == t.gewijzigd == 0 and t.gecontroleerd == len(verwacht)
    # Droog: niets ophalen.
    gehaald.clear()
    bijwerken.Ronde(database.session_factory(), bronnen=["de"], droog=True, melder=lambda t: None).draai()
    assert gehaald == []
    with database.session() as s:
        log = s.scalars(select(Bijwerking).order_by(Bijwerking.id)).all()
    assert [(b.bron, b.stelsel, b.nieuw) for b in log] == [("de", "DE", len(verwacht)), ("de", "DE", 0)]


def test_ronde_stopt_netjes_en_telt_fouten(schoon, monkeypatch):
    def bron(r):
        yield bijwerken.Taak(sleutel="x", stelsel="DE", wet_id="TEST-fout", ophalen=lambda: 1 / 0)
        yield bijwerken.Taak(sleutel="y", stelsel="DE", wet_id="TEST-goed", ophalen=lambda: _g(wet_id="TEST-goed"))

    monkeypatch.setitem(bijwerken.BRON_TAKEN, "de", bron)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    t = bijwerken.Ronde(database.session_factory(), bronnen=["de"], melder=lambda t: None).draai()[0]
    assert (t.fouten, t.nieuw) == (1, 1) and "ZeroDivisionError" in t.meldingen[0]

    def vol():
        raise ruimte.Stop("te weinig schijfruimte")

    monkeypatch.setattr(ruimte, "controleer", vol)
    r = bijwerken.Ronde(database.session_factory(), bronnen=["de"], melder=lambda t: None)
    assert r.draai() == [] and "schijfruimte" in r.gestopt


def test_http_conditioneel_en_retry(monkeypatch, tmp_path):
    monkeypatch.setenv("SYNOPTIKON_HTTP_TUSSENTIJD", "0")
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    monkeypatch.setattr(http, "_cache", {})
    verzoeken = []

    def antwoord(req):
        verzoeken.append(req)
        if len(verzoeken) == 1:
            return httpx.Response(503, headers={"Retry-After": "1"})
        if req.headers.get("If-None-Match") == '"v1"':
            return httpx.Response(304)
        return httpx.Response(200, headers={"ETag": '"v1"'}, content=b"tekst")

    c = http.client(transport=httpx.MockTransport(antwoord))
    with http.conditioneel() as cond:
        assert c.get("https://voorbeeld.test/wet").content == b"tekst"
    assert len(verzoeken) == 2  # 503, dan opnieuw
    with http.conditioneel():
        assert c.get("https://voorbeeld.test/wet").status_code == 200
    assert "If-None-Match" not in verzoeken[-1].headers  # niet bevestigd = niet onthouden
    http.bevestig(cond)
    with http.conditioneel(), pytest.raises(http.Ongewijzigd):
        c.get("https://voorbeeld.test/wet")
    assert c.get("https://voorbeeld.test/wet").status_code == 200  # buiten conditioneel(): gewoon ophalen


SRU = b"""<?xml version="1.0"?>
<sru:searchRetrieveResponse xmlns:sru="http://docs.oasis-open.org/ns/search-ws/sruResponse"
  xmlns:dcterms="http://purl.org/dc/terms/" xmlns:overheidbwb="http://standaarden.overheid.nl/bwb/terms/">
 <sru:records><sru:record><sru:recordData><gzd><originalData><overheidbwb:meta>
  <dcterms:identifier>BWBR0005537</dcterms:identifier><dcterms:title>Algemene wet bestuursrecht</dcterms:title>
  <dcterms:type>wet</dcterms:type></overheidbwb:meta></originalData><enrichedData>
  <overheidbwb:geldigheidsperiode_startdatum>2026-07-01</overheidbwb:geldigheidsperiode_startdatum>
  <overheidbwb:locatie_toestand>https://repository.officiele-overheidspublicaties.nl/bwb/BWBR0005537/x.xml</overheidbwb:locatie_toestand>
 </enrichedData></gzd></sru:recordData></sru:record></sru:records>
 <sru:nextRecordPosition>501</sru:nextRecordPosition>
</sru:searchRetrieveResponse>"""


def test_bwb_sru_lijst():
    regelingen, volgende = bwb.parse_sru(SRU)
    assert volgende == 501
    assert regelingen == [bwb.Regeling("BWBR0005537", "Algemene wet bestuursrecht", "wet", "2026-07-01",
                                       "https://repository.officiele-overheidspublicaties.nl/bwb/BWBR0005537/x.xml")]


class _Sru:
    """Een zoekdienst met `totaal` regelingen; de eerste `leeg` antwoorden vanaf positie 3 zijn een lege bladzijde,
    de `herhaald` daarna bladzijde 1 nog eens."""

    def __init__(self, totaal: int, leeg: int = 0, herhaald: int = 0) -> None:
        self.totaal, self.leeg, self.herhaald = totaal, leeg, herhaald

    def get(self, url, headers=None, params=None):
        import httpx

        start, per = params["startRecord"], params["maximumRecords"]
        eind = min(self.totaal, start + per - 1)
        nrs = range(start, eind + 1)
        if start == 3 and self.leeg:
            self.leeg -= 1
            nrs = range(0)
        elif start == 3 and self.herhaald:
            self.herhaald -= 1
            nrs = range(1, per + 1)
        records = "".join(f"<record><recordData><gzd><meta xmlns:d='http://purl.org/dc/terms/'><d:identifier>BWBR{n}</d:identifier></meta>"
                          f"<o:locatie_toestand xmlns:o='http://standaarden.overheid.nl/bwb/terms/'>https://x/{n}.xml</o:locatie_toestand>"
                          "</gzd></recordData></record>" for n in nrs)
        volgende = f"<nextRecordPosition>{eind + 1}</nextRecordPosition>" if eind < self.totaal else ""
        return httpx.Response(200, request=httpx.Request("GET", url), text=(
            "<searchRetrieveResponse xmlns='http://docs.oasis-open.org/ns/search-ws/sruResponse'>"
            f"<numberOfRecords>{self.totaal}</numberOfRecords><records>{records}</records>{volgende}</searchRetrieveResponse>"))


def test_bwb_lege_of_herhaalde_bladzijde_wordt_opnieuw_gevraagd(monkeypatch):
    monkeypatch.setattr(bwb.time, "sleep", lambda s: None)
    assert len(bwb.geldende(_Sru(5, leeg=2), soorten=("wet",), per_pagina=2)) == 5
    assert len(bwb.geldende(_Sru(5, leeg=1, herhaald=2), soorten=("wet",), per_pagina=2)) == 5
    assert bwb.geldende(_Sru(0), soorten=("wet",), per_pagina=2) == []


def test_bwb_halve_lijst_is_een_fout(monkeypatch):
    monkeypatch.setattr(bwb.time, "sleep", lambda s: None)
    for dienst in (_Sru(5, leeg=99), _Sru(5, herhaald=99)):
        with pytest.raises(bwb.OnvolledigeLijst):
            bwb.geldende(dienst, soorten=("wet",), per_pagina=2)


def test_legi_afkorting():
    assert legi.afkorting("Code du travail") == "C. trav."
    assert legi.afkorting("Code minier ") == "Code minier"


def test_store_hash_volgt_inhoud():
    a = store.inhoud_hash(_g().artikelen)
    assert a == store.inhoud_hash(_g(versie="anders").artikelen)
    assert a != store.inhoud_hash(_g(tekst="Anders.").artikelen)


def test_wetteksten_toont_bijhouden(client, schoon):
    with database.session() as s:
        bijwerken.vergelijk(s, "DE", _g(), None, None, kern=False, historie=False)
        s.add(Bijwerking(bron="de", stelsel="DE", gecontroleerd=5, gewijzigd=1, fouten=2, melding="wetX: HTTPError: 500"))
        s.commit()
    r = client.get("/wetteksten")
    assert r.status_code == 200
    assert 'id="bijhouden"' in r.text and "wetX: HTTPError: 500" in r.text


def test_uscode_release_bepaalt_ophalen_en_gebruikt_bekend_pad(monkeypatch):
    from synoptikon.importers import register, uscode

    w = register.Wet("US", "42 U.S.C.", "uscode", "usc42", "Title 42 — The Public Health and Welfare")
    pagina = "releasepoints/us/pl/119/21/xml_usc42@119-21.zip"
    aanwezig = {("US", "usc42")}
    assert bijwerken._register_us_taak(w, aanwezig, pagina, "Public Law 119-21").actueel
    assert bijwerken._register_us_taak(w, aanwezig, pagina, "Public Law 119-22").actueel

    taak = bijwerken._register_us_taak(w, aanwezig, pagina, "Public Law 119-20")
    assert not taak.actueel and not taak.ontbreekt
    assert bijwerken._register_us_taak(w, set(), pagina, None).ontbreekt
    ophalen = []
    monkeypatch.setattr(uscode, "haal_op", lambda *args, **kwargs: ophalen.append((args, kwargs)) or _g(wet_id="usc42"))
    assert taak.ophalen().wet_id == "usc42"
    assert ophalen == [(("usc42",), {"titel": w.titel, "releasepad": pagina})]


def test_actuele_titel_wordt_zonder_download_gecontroleerd(schoon, monkeypatch):
    with database.session() as s:
        store.sla_op(s, "US", _g(wet_id="TEST-ACTUEEL"), "42 U.S.C.", kern=True)
        s.commit()
    gehaald = []
    taak = bijwerken.Taak(sleutel="US:TEST-ACTUEEL", stelsel="US", wet_id="TEST-ACTUEEL", actueel=True,
                          ophalen=lambda: gehaald.append("opgehaald"))
    monkeypatch.setitem(bijwerken.BRON_TAKEN, "register", lambda r: iter([taak]))
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    t = bijwerken.Ronde(database.session_factory(), bronnen=["register"], melder=lambda t: None).draai()[0]
    assert gehaald == [] and t.gecontroleerd == 1 and t.nieuw == t.gewijzigd == 0


def test_nieuwe_wetten_uit_het_register_nemen_hooguit_de_helft_van_de_tijd(schoon, monkeypatch):
    gehaald, klok = [], [0.0]

    def taak(i, ontbreekt=True):
        def ophalen():
            klok[0] += 60 * 20  # elke wet kost twintig minuten
            gehaald.append(i)
            return _g(wet_id=f"TEST-{i}")
        return bijwerken.Taak(sleutel=f"US:TEST-{i}", stelsel="US", wet_id=f"TEST-{i}", ophalen=ophalen, ontbreekt=ontbreekt)
    monkeypatch.setitem(bijwerken.BRON_TAKEN, "register", lambda r: iter([*map(taak, range(4)), taak(4, False)]))
    monkeypatch.setitem(bijwerken.BRON_TAKEN, "de", lambda r: iter([taak(5)]))
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    monkeypatch.setattr(bijwerken.time, "monotonic", lambda: klok[0])
    r = bijwerken.Ronde(database.session_factory(), bronnen=["register", "de"], melder=lambda t: None, max_minuten=100)
    t = r.draai()[0]
    assert gehaald == [0, 1, 2, 4, 5] and r.gestopt is None and t.meldingen == ["volgende nacht: TEST-3"]
    gehaald.clear()
    klok[0] = 0.0
    bijwerken.Ronde(database.session_factory(), bronnen=["register"], melder=lambda t: None, max_minuten=100).draai()
    assert gehaald == [0, 1, 2, 3, 4]  # alleen deze bron: dan mag alle tijd naar nieuwe wetten


def test_ontbrekende_wet_is_in_elk_deel_aan_de_beurt(schoon, monkeypatch):
    """Een wet die nog niet in de database staat, wacht niet op zijn eigen dag (NL-gat van 09-12-2026: deel 3 viel uit)."""
    gehaald = []

    def bron(r):
        for i in range(30):
            wid = f"TEST-{i}"
            yield bijwerken.Taak(sleutel=f"NL:{wid}", stelsel="NL", wet_id=wid, ontbreekt=i < 10,
                                 ophalen=lambda wid=wid: (gehaald.append(wid), _g(wet_id=wid))[1])

    monkeypatch.setitem(bijwerken.BRON_TAKEN, "nl", bron)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    t = bijwerken.Ronde(database.session_factory(), bronnen=["nl"], deel=(2, 3), melder=lambda t: None).draai()[0]
    verwacht = [f"TEST-{i}" for i in range(30) if i < 10 or bijwerken.deel_van(f"NL:TEST-{i}", 3) == 2]
    assert gehaald == verwacht and t.nieuw == len(verwacht)


def test_nl_verdragen_bron_met_taalversies_en_deel(schoon, monkeypatch):
    """De nachtronde houdt de BWBV-verdragen bij op dezelfde dag als nl, met elke taalversie als Wettekst."""
    from pathlib import Path

    fix = Path(__file__).parent / "fixtures" / "bwbv_evrm.xml"
    url = "https://repository.officiele-overheidspublicaties.nl/bwb/BWBV0009999/2021-08-01_0/xml/BWBV0009999_2021-08-01_0.xml"
    gevraagd = []
    monkeypatch.setattr(bwb, "geldende", lambda c=None, soorten=bwb.SOORTEN: (
        gevraagd.append(soorten) or [bwb.Regeling("BWBV0009999", "EVRM", "verdrag", "2021-08-01", url)]))
    opgehaald = []

    class NepClient:
        def get(self, link):
            opgehaald.append(link)
            return httpx.Response(200, request=httpx.Request("GET", link), content=fix.read_bytes())

        def close(self):
            pass

    monkeypatch.setattr(bijwerken.http, "client", lambda **kw: NepClient())
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    assert "nl-verdragen" in bijwerken.BRONNEN and "nl-verdragen" in bijwerken.BRON_TAKEN

    k = bijwerken.deel_van("NL:BWBV0009999", 7)
    try:
        t = bijwerken.Ronde(database.session_factory(), bronnen=["nl-verdragen"], deel=(k, 7), melder=lambda t: None).draai()[0]
        assert gevraagd == [("verdrag",)]
        assert (t.bron, t.stelsel, t.gecontroleerd, t.nieuw, t.fouten) == ("nl-verdragen", "NL", 1, 1, 0)
        with database.session() as s:
            rijen = {w.wet_id: w for w in s.scalars(
                select(Wettekst).where(Wettekst.stelsel_code == "NL", Wettekst.wet_id.like("BWBV0009999%")))}
        assert set(rijen) == {"BWBV0009999", "BWBV0009999.en"}
        assert rijen["BWBV0009999"].taal == "nl" and rijen["BWBV0009999.en"].taal == "en"
        assert all(w.versie == "2021-08-01" and w.kern is False for w in rijen.values())
        assert opgehaald == [url]

        # Ingelezen met een oudere lezer: één keer opnieuw ophalen, ook al is de versie van de bron gelijk.
        with database.session() as s:
            s.execute(update(Wettekst).where(Wettekst.wet_id.like("BWBV0009999%"))
                      .values(gecontroleerd=bwb.LEZER_SINDS - timedelta(hours=1)))
            s.commit()
        t = bijwerken.Ronde(database.session_factory(), bronnen=["nl-verdragen"], deel=(k, 7), melder=lambda t: None).draai()[0]
        assert (t.gecontroleerd, t.nieuw, t.gewijzigd, t.fouten) == (1, 0, 0, 0) and opgehaald == [url, url]
        opgehaald.pop()

        # Tweede ronde: ongewijzigde versie kost geen download; op een ander deel is het verdrag niet aan de beurt.
        t = bijwerken.Ronde(database.session_factory(), bronnen=["nl-verdragen"], deel=(k, 7), melder=lambda t: None).draai()[0]
        assert (t.gecontroleerd, t.nieuw, t.fouten) == (1, 0, 0) and opgehaald == [url]
        opgehaald.clear()
        ander = k % 7 + 1
        r = bijwerken.Ronde(database.session_factory(), bronnen=["nl-verdragen"], deel=(ander, 7), melder=lambda t: None)
        assert r.draai() == [] and opgehaald == []
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.wet_id.like("BWBV0009999%")))
            s.commit()


def test_pl_bron_volgt_metadata_en_deel(schoon, monkeypatch):
    """De nachtronde houdt de geldende ustawy bij: alleen een nieuwe tekst jednolity kost een pdf-download."""
    from synoptikon.importers import sejm, sejm_register

    regelingen = [sejm_register.Ustawa(f"TEST-PL-{i}", f"Ustawa {i}") for i in (1, 2, 3)]
    # Een kernwet uit het register doet de bron niet nog eens over.
    regelingen.append(sejm_register.Ustawa("DU/1964/93", "Kodeks cywilny"))
    monkeypatch.setattr(sejm_register, "geldende", lambda: regelingen)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    gezien: list[tuple[str, str | None]] = []
    nieuwe_tekst = {"aan": False}

    def haal(wet_id, titel=None, *, bestaande_versie=None):
        gezien.append((wet_id, bestaande_versie))
        if bestaande_versie == "2026-01-01" and not nieuwe_tekst["aan"]:
            raise http.Ongewijzigd(wet_id)
        if wet_id == "TEST-PL-3":
            raise sejm.PdfTeGroot("pdf 31,0 MB (maximaal 30 MB)")
        return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie="2026-02-01" if nieuwe_tekst["aan"] else "2026-01-01",
                          bron_url=None, artikelen=[] if wet_id == "TEST-PL-2"
                          else [Artikel("1", "Nieuwe tekst." if nieuwe_tekst["aan"] else "Tekst.")])

    monkeypatch.setattr(sejm, "haal_op", haal)
    assert "pl" in bijwerken.BRONNEN and "pl" in bijwerken.BRON_TAKEN
    gemeld: list[str] = []

    t = bijwerken.Ronde(database.session_factory(), bronnen=["pl"], melder=gemeld.append).draai()[0]
    assert gezien == [("TEST-PL-1", None), ("TEST-PL-2", None), ("TEST-PL-3", None)]
    assert (t.bron, t.stelsel, t.gecontroleerd, t.nieuw, t.gewijzigd, t.fouten) == ("pl", "PL", 3, 1, 0, 0)
    assert any("overgeslagen" in m for m in gemeld)
    with database.session() as s:
        assert s.get(ZonderTekst, ("PL", "TEST-PL-2")) is not None
        assert s.get(ZonderTekst, ("PL", "TEST-PL-3")) is not None
        assert s.get(ZonderTekst, ("PL", "TEST-PL-1")) is None
        assert s.scalar(select(Wettekst).where(Wettekst.stelsel_code == "PL", Wettekst.wet_id == "TEST-PL-1")) is not None

    # Wat zonder tekst bleef, kost geen nieuwe poging; de rest vergelijkt alleen de metadata.
    gezien.clear()
    k = bijwerken.deel_van("PL:TEST-PL-1", 7)
    t = bijwerken.Ronde(database.session_factory(), bronnen=["pl"], deel=(k, 7), melder=lambda t: None).draai()[0]
    assert gezien == [("TEST-PL-1", "2026-01-01")]
    assert (t.gecontroleerd, t.nieuw, t.gewijzigd, t.fouten) == (1, 0, 0, 0)

    # Een nieuwe tekst jednolity wordt in place bijgewerkt; een ander deel is de wet niet aan de beurt.
    nieuwe_tekst["aan"] = True
    t = bijwerken.Ronde(database.session_factory(), bronnen=["pl"], deel=(k, 7), melder=lambda t: None).draai()[0]
    assert (t.gecontroleerd, t.nieuw, t.gewijzigd, t.fouten) == (1, 0, 1, 0)
    gezien.clear()
    ander = k % 7 + 1
    r = bijwerken.Ronde(database.session_factory(), bronnen=["pl"], deel=(ander, 7), melder=lambda t: None)
    assert r.draai() == [] and gezien == []


def test_alleen_een_titel_wordt_vastgelegd_tot_er_tekst_is(schoon, monkeypatch):
    from synoptikon.models import ZonderTekst

    leeg = _g(wet_id="TEST-LEEG")
    leeg.artikelen = []
    antwoord = [leeg]
    monkeypatch.setitem(bijwerken.BRON_TAKEN, "de", lambda r: iter([bijwerken.Taak(
        sleutel="DE:TEST-LEEG", stelsel="DE", wet_id="TEST-LEEG", titel_alleen=True, ophalen=lambda: antwoord[0])]))
    monkeypatch.setattr(ruimte, "controleer", lambda: None)

    def ronde():
        bijwerken.Ronde(database.session_factory(), bronnen=["de"], melder=lambda t: None).draai()
        with database.session() as s:
            return s.get(ZonderTekst, ("DE", "TEST-LEEG")) is not None

    assert ronde()
    antwoord[0] = _g(wet_id="TEST-LEEG")
    assert not ronde()


def test_de_haalt_wetten_van_voor_de_parserwijziging_helemaal_op(schoon, monkeypatch):
    from datetime import timedelta

    from synoptikon.importers import gii, store

    with database.session() as s:
        for wid, dagen in (("test-oud", -1), ("test-nieuw", 1)):
            store.sla_op(s, "DE", _g(wet_id=wid), "T", kern=False).gecontroleerd = gii.PARSER_SINDS + timedelta(days=dagen)
        s.commit()
    monkeypatch.setattr(gii, "toc", lambda c=None: [("", "test-oud"), ("", "test-nieuw"), ("", "test-weg")])
    r = bijwerken.Ronde(database.session_factory(), melder=lambda t: None)
    assert [(t.wet_id, t.conditioneel, t.ontbreekt) for t in bijwerken._de(r)] == [
        ("test-oud", False, False), ("test-nieuw", True, False), ("test-weg", False, True)]


def test_elke_bron_apart_een_afgebroken_bron_kost_alleen_zichzelf(schoon, monkeypatch):
    """#70: een bron die zonder uitkomst stopt (OOM-killer, crash) staat als fout in het logboek; de volgende bron loopt."""
    import os

    def kapot(r):
        os._exit(9)
        yield  # pragma: no cover

    def goed(r):
        yield bijwerken.Taak(sleutel="NL:TEST-apart", stelsel="NL", wet_id="TEST-apart", ophalen=lambda: _g(wet_id="TEST-apart"))

    monkeypatch.setitem(bijwerken.BRON_TAKEN, "de", kapot)
    monkeypatch.setitem(bijwerken.BRON_TAKEN, "nl", goed)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    r = bijwerken.Ronde(database.session_factory(), bronnen=["de", "nl"], melder=lambda t: None, apart=True)
    tellingen = r.draai()
    assert r.gestopt is None
    assert [(t.bron, t.fouten, t.nieuw) for t in tellingen] == [("de", 1, 0), ("nl", 0, 1)]
    with database.session() as s:
        log = {b.bron: b for b in s.scalars(select(Bijwerking))}
        assert "exitcode 9" in log["de"].melding and log["nl"].nieuw == 1
        assert s.scalars(select(Wettekst).where(Wettekst.wet_id == "TEST-apart")).first() is not None


def test_tijd_op_in_een_subproces_stopt_de_hele_ronde(schoon, monkeypatch):
    def traag(r):
        raise ruimte.Stop("tijd op (--max-minuten)")
        yield  # pragma: no cover

    gehaald = []
    monkeypatch.setitem(bijwerken.BRON_TAKEN, "de", traag)
    monkeypatch.setitem(bijwerken.BRON_TAKEN, "nl", lambda r: iter(gehaald.append("nl") or ()))
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    r = bijwerken.Ronde(database.session_factory(), bronnen=["de", "nl"], melder=lambda t: None, apart=True)
    r.draai()
    assert "tijd op" in r.gestopt and gehaald == []


def test_boven_het_plafond_geen_nieuwe_wetten_uit_volledige_registers(schoon, monkeypatch):
    gehaald = []

    def bron(r):
        for wid, kern in [("TEST-kern", True), ("TEST-bulk", False)]:
            yield bijwerken.Taak(sleutel=f"NL:{wid}", stelsel="NL", wet_id=wid, kern=kern, ontbreekt=True,
                                 ophalen=lambda wid=wid: (gehaald.append(wid), _g(wet_id=wid))[1])

    monkeypatch.setitem(bijwerken.BRON_TAKEN, "nl", bron)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    monkeypatch.setattr(ruimte, "data_gb", lambda: 41.0)
    t = bijwerken.Ronde(database.session_factory(), bronnen=["nl"], melder=lambda t: None).draai()[0]
    assert gehaald == ["TEST-kern"] and any("plafond" in m for m in t.meldingen)


# --- aanvullen (#275) -----------------------------------------------------------------

@pytest.fixture
def aanvullen(schoon, monkeypatch):
    """AT met vijf wetten in het register, twee al aanwezig; geen netwerk."""
    from synoptikon.importers import ris, ris_register

    bijwerken._aanvullen_bestand().unlink(missing_ok=True)
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "AT"))
        s.execute(delete(ZonderTekst).where(ZonderTekst.stelsel_code == "AT"))
        s.commit()
    gehaald, stand = [], {"stuk": set()}
    monkeypatch.setattr(ris_register, "geldende_gesetze", lambda: {"TEST-a", "TEST-b", "TEST-c", "TEST-d", "TEST-e"})

    def haal(nr, titel=None):
        gehaald.append(nr)
        if nr in stand["stuk"]:
            raise RuntimeError("bron stuk")
        return _g(wet_id=nr)

    monkeypatch.setattr(ris, "haal_op", haal)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    monkeypatch.setattr(ruimte, "data_gb", lambda: 1.0)
    with database.session() as s:
        for nr in ("TEST-a", "TEST-b"):
            store.sla_op(s, "AT", _g(wet_id=nr), None, kern=False)
        s.commit()
    yield gehaald, stand
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "AT"))
        s.execute(delete(ZonderTekst).where(ZonderTekst.stelsel_code == "AT"))
        s.commit()
    bijwerken._aanvullen_bestand().unlink(missing_ok=True)


def _vul(**kw):
    r = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["AT"], melder=lambda t: None, **kw)
    r.draai()
    return r


def test_aanvullen_haalt_alleen_ontbrekende_wetten_en_gaat_verder(aanvullen):
    gehaald, _ = aanvullen
    r = _vul(limiet=2)
    assert gehaald == ["TEST-c", "TEST-d"] and r.rest["AT"] == 1
    r = _vul()
    assert gehaald == ["TEST-c", "TEST-d", "TEST-e"] and r.rest["AT"] == 0
    assert [m for m in r.tellingen[0].meldingen if "nog te gaan" in m] == ["nog te gaan: 0"]
    _vul()
    assert len(gehaald) == 3  # alles staat erin: niets meer


def _maak_oud(dagen: int, *ids: str) -> None:
    from datetime import timedelta

    with database.session() as s:
        for i in ids:
            s.execute(update(Wettekst).where(Wettekst.wet_id == i).values(gecontroleerd=bijwerken.now() - timedelta(days=dagen)))
        s.commit()


def test_aanvullen_ververst_na_het_ontbrekende_wat_het_langst_niet_nagekeken_is(aanvullen):
    gehaald, stand = aanvullen
    _maak_oud(20, "TEST-a")
    _maak_oud(40, "TEST-b")
    _vul()
    assert gehaald == ["TEST-c", "TEST-d", "TEST-e", "TEST-b"]  # een dertigste van twee wetten is er één
    _vul()
    assert gehaald[4:] == ["TEST-a"]
    _vul()
    assert len(gehaald) == 5  # alles is deze week nagekeken


def test_aanvullen_verversen_mislukt_houdt_de_oude_tekst(aanvullen):
    gehaald, stand = aanvullen
    _vul()
    _maak_oud(20, "TEST-a")
    _maak_oud(40, "TEST-b")
    stand["stuk"].add("TEST-b")
    _vul()
    _vul()
    assert gehaald[3:] == ["TEST-b", "TEST-a"]  # de stukke wet houdt de volgende niet op
    with database.session() as s:
        assert s.get(ZonderTekst, ("AT", "TEST-b")) is None
        assert s.scalar(select(Wettekst).where(Wettekst.wet_id == "TEST-b")) is not None


def test_aanvullen_droog_telt_wat_er_te_gaan_is(aanvullen):
    gehaald, _ = aanvullen
    r = _vul(droog=True)
    assert gehaald == [] and r.rest["AT"] == 3 and r.tellingen[0].gecontroleerd == 3


def test_aanvullen_stopt_een_kwartier_voor_het_einde(aanvullen):
    gehaald, _ = aanvullen
    r = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["AT"], melder=lambda t: None, max_minuten=10)
    r.draai()  # 10 minuten is minder dan de marge van 15: niets
    assert gehaald == [] and r.gestopt is None
    r = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["AT"], melder=lambda t: None, max_minuten=240)
    r.draai()
    assert len(gehaald) == 3


def test_aanvullen_drie_nachten_mislukt_wordt_zonder_tekst(aanvullen, monkeypatch):
    gehaald, stand = aanvullen
    stand["stuk"].add("TEST-d")
    for dag in ("2026-12-23", "2026-12-24"):
        monkeypatch.setattr(bijwerken, "_vandaag", lambda dag=dag: dag)
        r = _vul()
        assert any(t.fouten == 1 for t in r.tellingen)
        with database.session() as s:
            assert s.get(ZonderTekst, ("AT", "TEST-d")) is None
    assert bijwerken._lees_pogingen()["AT:TEST-d"]["n"] == 2
    monkeypatch.setattr(bijwerken, "_vandaag", lambda: "2026-12-25")
    r = _vul()
    with database.session() as s:
        z = s.get(ZonderTekst, ("AT", "TEST-d"))
        assert z is not None and "3 nachten" in z.titel and "bron stuk" in z.titel
    assert "AT:TEST-d" not in bijwerken._lees_pogingen() and gehaald.count("TEST-d") == 3
    assert [m for m in r.tellingen[0].meldingen if "nog te gaan" in m] == ["nog te gaan: 0"]
    _vul()
    assert gehaald.count("TEST-d") == 3  # daarna niet meer geprobeerd


def test_aanvullen_telt_een_nacht_maar_één_keer(aanvullen, monkeypatch):
    _, stand = aanvullen
    stand["stuk"].add("TEST-d")
    monkeypatch.setattr(bijwerken, "_vandaag", lambda: "2026-12-23")
    for _ in range(4):
        _vul()
    assert bijwerken._lees_pogingen()["AT:TEST-d"]["n"] == 1


def test_aanvullen_boven_het_plafond_niets(aanvullen, monkeypatch):
    gehaald, _ = aanvullen
    monkeypatch.setattr(ruimte, "data_gb", lambda: 41.0)
    _vul()
    assert gehaald == []


def test_aanvullen_gaat_door_als_een_lijst_niet_op_te_halen_is(aanvullen, monkeypatch):
    from synoptikon.importers import retsinformation_register, ris_register

    def stuk():
        raise RuntimeError("bron weg")

    monkeypatch.setattr(ris_register, "geldende_gesetze", stuk)
    monkeypatch.setattr(retsinformation_register, "geldende_love", lambda: set())
    meldingen = []
    bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["AT", "DK"], melder=meldingen.append).draai()
    assert any("AT: lijst niet op te halen" in m for m in meldingen)
    assert any("aanvullen DK: 0 te gaan" in m for m in meldingen)


# --- aanvullen: CH, NO, HK en QC (#276) -------------------------------------------------

@pytest.mark.parametrize("stelsel,module,lijst,haal,buiten,kern", [
    ("CH", "fedlex", "geldende_bundesgesetze", "haal_op", "eli/cc/1999/TEST-buiten", "eli/cc/24/233_245_233"),
    ("NO", "lovdata", "geldende_ids", "haal_op", "2099-01-01-1", "1918-05-31-4"),
    ("HK", "hkel", "geldende_ordinances", "haal_op", "cap9999", "cap26"),
    ("QC", "quebec_register", "geldende_wetten", None, "TEST-QC-1", "C-25.01"),
    ("SE", "riksdagen", "geldende_wetten", "haal_op", "sfs-2099-1", "sfs-1915-218"),
    ("JP", "egov", "geldende_wetten", "haal_op", "TEST-JP-1", "129AC0000000089"),
    ("AU", "legau_register", "geldende_acts", None, "C2099A00001", "C2004A00109"),
    ("SC", "legislation_uk_register", "aan_te_vullen", None, "asp/2099/1", "asp/2000/5"),
    ("GB-NIR", "legislation_uk_register", "aan_te_vullen", None, "nisi/2099/1", "nisi/1989/2405"),
    ("IE", "irish_statute_register", "aan_te_vullen", None, "2099/act/1", "1980/act/16"),
    ("MT", "legislation_mt", "geldende_wetten", "haal_geldend", "cap/9999", "cap/16"),
])
def test_aanvullen_nieuwe_stelsels_halen_wetten_buiten_de_kern(schoon, monkeypatch, stelsel, module, lijst, haal, buiten, kern):
    import importlib

    from synoptikon.importers import irish_statute, legau, legislation_uk, quebec

    bijwerken._aanvullen_bestand().unlink(missing_ok=True)
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id.in_([buiten, kern])))
        s.commit()
    m = importlib.import_module(f"synoptikon.importers.{module}")
    monkeypatch.setattr(m, lijst, lambda *a, **k: {buiten, kern})
    gehaald = []

    def haal_een(i, titel=None):
        gehaald.append(i)
        return _g(wet_id=i)

    monkeypatch.setattr({"QC": quebec, "AU": legau, "SC": legislation_uk, "GB-NIR": legislation_uk, "IE": irish_statute}.get(stelsel, m), haal or "haal_op", haal_een)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    monkeypatch.setattr(ruimte, "data_gb", lambda: 1.0)
    r = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=[stelsel], melder=lambda t: None)
    r.draai()
    assert gehaald == [buiten]  # de kernwet loopt via `register`, niet via aanvullen
    with database.session() as s:
        assert s.scalars(select(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id == buiten)).first() is not None
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id == buiten))
        s.commit()
    bijwerken._aanvullen_bestand().unlink(missing_ok=True)


def test_aanvullen_mn_haalt_wetten_uit_de_lijst_van_legalinfo(schoon, monkeypatch):
    from synoptikon.importers import legalinfo_mn, legalinfo_register

    bijwerken._aanvullen_bestand().unlink(missing_ok=True)
    buiten, kern = "999999", "299"
    with database.session() as s:
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "MN", Wettekst.wet_id.in_([buiten, kern])))
        s.commit()
    monkeypatch.setattr(legalinfo_register, "geldende_wetten", lambda: {buiten: "ТЕСТ ХУУЛЬ", kern: "Иргэний хууль"})
    gehaald = []

    def haal_een(i, titel=None):
        gehaald.append((i, titel))
        return _g(wet_id=i)

    monkeypatch.setattr(legalinfo_mn, "haal_op", haal_een)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    monkeypatch.setattr(ruimte, "data_gb", lambda: 1.0)
    bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["MN"], melder=lambda t: None).draai()
    assert gehaald == [(buiten, "ТЕСТ ХУУЛЬ")]  # de kernwet loopt via `register`, niet via aanvullen
    with database.session() as s:
        assert s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "MN", Wettekst.wet_id == buiten)).first() is not None
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "MN", Wettekst.wet_id == buiten))
        s.commit()
    bijwerken._aanvullen_bestand().unlink(missing_ok=True)


# --- aanvullen: ES, CA en TR (#277) -----------------------------------------------------

@pytest.mark.parametrize("stelsel,module,register_module,lijst,buiten,kern", [
    ("ES", "boe", "boe_register", "geldende_wetten", "BOE-A-2099-1", "BOE-A-1889-4763"),
    ("CA", "justicelaws", "justicelaws_register", "geldende_acts", "Z-999", "C-46"),
    ("TR", "mevzuat", "mevzuat_register", "geldende_wetten", "99999", "4721"),
])
def test_aanvullen_es_ca_tr_halen_wetten_buiten_de_kern(schoon, monkeypatch, stelsel, module, register_module, lijst, buiten, kern):
    import importlib

    bijwerken._aanvullen_bestand().unlink(missing_ok=True)
    m = importlib.import_module(f"synoptikon.importers.{module}")
    reg = importlib.import_module(f"synoptikon.importers.{register_module}")
    monkeypatch.setattr(reg, lijst, lambda *a, **k: {buiten, kern})
    gehaald = []

    def haal_een(i, titel=None):
        gehaald.append(i)
        return _g(wet_id=i)

    monkeypatch.setattr(m, "haal_op", haal_een)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    monkeypatch.setattr(ruimte, "data_gb", lambda: 1.0)
    r = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=[stelsel], melder=lambda t: None)
    r.draai()
    assert gehaald == [buiten]  # de kernwet loopt via `register`, niet via aanvullen
    with database.session() as s:
        assert s.scalars(select(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id == buiten)).first() is not None
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id == buiten))
        s.commit()
    bijwerken._aanvullen_bestand().unlink(missing_ok=True)


def test_boe_uitgeschreven_artikelnummers_alleen_zonder_cijferartikelen():
    from synoptikon.importers import boe

    def xml(*koppen):
        blokken = "".join(f'<bloque tipo="precepto"><version fecha_vigencia="19910315"><p class="articulo">{k}</p>'
                          f'<p class="parrafo">Texto {n}.</p></version></bloque>' for n, k in enumerate(koppen))
        return f"<response><data><texto>{blokken}</texto></data></response>".encode()

    g = boe.parse(xml("Artículo primero. Objeto.", "Artículo vigésimo primero.", "Artículo treinta y uno.", "Artículo único bis.",
                      "Artículo adicional."), "X")
    assert [a.nummer for a in g.artikelen] == ["1", "21", "31", "único bis"]
    assert g.artikelen[0].opschrift == "Objeto"
    assert [a.nummer for a in boe.parse(xml("Artículo único.", "Artículo 2. Ámbito."), "X").artikelen] == ["2"]


def test_boe_artikelkoppen_met_letter_accent_en_opschrift_zonder_punt():
    """#417: "treinta y tres a)", "dieciocho quáter" en "primero Finalidad" (BOE-A-1980-22501, -1982-837, -1980-9323)."""
    from synoptikon.importers import boe

    def xml(*koppen):
        blokken = "".join(f'<bloque tipo="precepto"><version fecha_vigencia="19820101"><p class="articulo">{k}</p>'
                          f'<p class="parrafo">Texto {n}.</p></version></bloque>' for n, k in enumerate(koppen))
        return f"<response><data><texto>{blokken}</texto></data></response>".encode()

    g = boe.parse(xml("Artículo treinta y tres.", "Artículo treinta y tres a).", "Artículo dieciocho quáter",
                      "Artículo ciento seis quáter.", "Artículo primero Finalidad.", "Artículo segundo Ámbito de aplicación"), "X")
    assert [(a.nummer, a.opschrift) for a in g.artikelen] == [
        ("33", None), ("33 a", None), ("18 quater", None), ("106 quater", None), ("1", "Finalidad"), ("2", "Ámbito de aplicación")]
    with pytest.raises(ValueError):
        boe.parse(xml("Artículo primero.", "Artículo sesenta y pico Objeto"), "X")


def test_mevzuat_titel_over_meer_regels():
    from synoptikon.importers import mevzuat

    html = ("<body><p>PASAPORT VE</p><p>HARÇLAR KANUNU[1][2]</p><p></p><p>Kanun Numarası : 1</p>"
            "<p>MADDE 1- Metin.</p></body>").encode()
    assert mevzuat.parse(html, "1").titel == "PASAPORT VE HARÇLAR KANUNU"


def test_boe_uitgeschreven_artikelnummers_boven_59():
    from synoptikon.importers import boe

    def xml(*koppen):
        blokken = "".join(f'<bloque tipo="precepto"><version fecha_vigencia="19541217"><p class="articulo">{k}</p>'
                          f'<p class="parrafo">Texto {n}.</p></version></bloque>' for n, k in enumerate(koppen))
        return f"<response><data><texto>{blokken}</texto></data></response>".encode()

    g = boe.parse(xml("Artículo sesenta.", "Artículo cuarenta siete.", "Artículo ciento veintiocho.",
                      "Artículo sexagésimo primero.", "Artículo centésimo segundo.", "Artículo cien."), "X")
    assert [a.nummer for a in g.artikelen] == ["60", "47", "128", "61", "102", "100"]
    g = boe.parse(xml("Artículo decimoctavo.", "Artículo vigesimoctavo.", "Artículo decimotercer."), "X")
    assert [a.nummer for a in g.artikelen] == ["18", "28", "13"]
    for kop in ("Artículo sesenta y pico.", "Artículo vigesimonono."):
        with pytest.raises(ValueError):
            boe.parse(xml("Artículo primero.", kop), "X")


def test_aanvullen_cz_haalt_ontbrekende_en_verouderde_wetten(schoon, monkeypatch):
    """CZ: nieuwe wetten met titel; een opgeslagen wet alleen opnieuw als er een andere versie geldt (#303)."""
    from synoptikon.importers import esbirka, esbirka_register

    bijwerken._aanvullen_bestand().unlink(missing_ok=True)
    index = {"sb/1900/1": ["0000-00-00", "2020-01-01"], "sb/1900/2": ["0000-00-00"], "sb/2026/9": ["0000-00-00"]}
    stand = {"sb/1900/1": ("Zákon A", date(1900, 1, 1)), "sb/1900/2": ("Zákon B", date(1900, 1, 1)),
             "sb/2026/9": ("Zákon C", date(2999, 1, 1))}  # nog niet in werking: niet in de lijst
    gehaald = []

    def haal(i, titel=None, **k):
        gehaald.append((i, titel))
        datum = esbirka.kies_datum(index[i], ingegaan=True)
        return Geparseerd(wet_id=i, titel=titel, versie=esbirka.versienaam(datum), bron_url=esbirka.bron_url(i, datum),
                          artikelen=[Artikel(nummer="1", tekst="Text.")])

    monkeypatch.setattr(esbirka, "versies", lambda: index)
    monkeypatch.setattr(esbirka, "haal_op", haal)
    monkeypatch.setattr(esbirka_register, "geldende_wetten", lambda: stand)

    def ronde():
        gehaald.clear()
        bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["CZ"], melder=lambda t: None).draai()
        return list(gehaald)

    assert ronde() == [("sb/1900/1", "Zákon A"), ("sb/1900/2", "Zákon B")]
    assert ronde() == []  # zelfde versie: niets ophalen
    index["sb/1900/1"].append("2026-01-01")  # nieuwe versie, zelfde tekst
    assert ronde() == [("sb/1900/1", "Zákon A")] and ronde() == []
    with database.session_factory()() as s:
        w = s.scalars(select(Wettekst).where(Wettekst.wet_id == "sb/1900/1")).one()
        assert (w.versie, w.bron_url) == ("2026-01-01", "https://e-sbirka.gov.cz/sb/1900/1/2026-01-01")
        assert wetboek.voorbehoud(w) == wetboek.ESBIRKA_VOORBEHOUD
    # mislukt het verversen, dan houdt de wet haar tekst en wordt ze nooit `ZonderTekst`
    index["sb/1900/1"].append("2026-02-01")

    def stuk(i, titel=None, **k):
        raise RuntimeError("bron stuk")

    monkeypatch.setattr(esbirka, "haal_op", stuk)
    for dag in ("2026-12-23", "2026-12-24", "2026-12-25", "2026-12-26"):
        monkeypatch.setattr(bijwerken, "_vandaag", lambda dag=dag: dag)
        ronde()
    with database.session_factory()() as s:
        assert s.get(ZonderTekst, ("CZ", "sb/1900/1")) is None
        assert s.scalars(select(Wettekst).where(Wettekst.wet_id == "sb/1900/1")).one().versie == "2026-01-01"
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "CZ", Wettekst.wet_id.like("sb/1900/%")))
        s.commit()


def test_aanvullen_es_ververst_na_een_week_en_bij_een_versie_die_nog_niet_geldt(schoon, monkeypatch):
    from datetime import timedelta

    from synoptikon.importers import boe, boe_register
    from synoptikon.models import now

    bijwerken._aanvullen_bestand().unlink(missing_ok=True)
    monkeypatch.setattr(boe_register, "geldende_wetten", lambda: {"BOE-A-2099-1", "BOE-A-2099-2", "BOE-A-2099-3"})
    gehaald = []

    def haal(i, titel=None):
        gehaald.append(i)
        return Geparseerd(wet_id=i, titel="Ley", versie="2026-01-01", bron_url=None, artikelen=[Artikel(nummer="1", tekst="Texto.")])

    monkeypatch.setattr(boe, "haal_op", haal)

    def ronde():
        gehaald.clear()
        bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["ES"], melder=lambda t: None).draai()
        return list(gehaald)

    def rij(s, i):
        return s.scalars(select(Wettekst).where(Wettekst.stelsel_code == "ES", Wettekst.wet_id == i)).one()

    assert ronde() == ["BOE-A-2099-1", "BOE-A-2099-2", "BOE-A-2099-3"]
    assert ronde() == []  # net nagekeken
    with database.session_factory()() as s:
        rij(s, "BOE-A-2099-1").versie = "9999-99-99"  # zoals opgeslagen vóór #184: een versie die nog niet geldt
        rij(s, "BOE-A-2099-2").gecontroleerd = now() - timedelta(days=8)
        s.commit()
    assert ronde() == ["BOE-A-2099-1", "BOE-A-2099-2"]
    assert ronde() == []
    with database.session_factory()() as s:
        assert rij(s, "BOE-A-2099-1").versie == "2026-01-01"
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "ES", Wettekst.wet_id.like("BOE-A-2099-%")))
        s.commit()
    bijwerken._aanvullen_bestand().unlink(missing_ok=True)


def test_cz_herbouwt_de_systematiek_ook_bij_gelijke_tekst(schoon):
    """De Ústava die al in de database staat krijgt haar bereiken in čl. zonder dat de tekst verandert (#303)."""
    def g(versie):
        return Geparseerd(wet_id="sb/1900/3", titel="Ústava", versie=versie, bron_url=None, stijl="Art",
                          artikelen=[Artikel("1", "Text.", pad="HLAVA PRVNÍ"), Artikel("2", "Text.", pad="HLAVA PRVNÍ")])

    taak = bijwerken.Taak(sleutel="CZ:sb/1900/3", stelsel="CZ", wet_id="sb/1900/3", ophalen=lambda: g("2026-01-01"),
                          wet=lambda g, b: "Ústava", historie=True, systematiek=True)
    r = bijwerken.Ronde(database.session_factory(), melder=lambda t: None)
    eigen = Systematiek.wet == "Ústava", Systematiek.stelsel_code == "CZ"
    with database.session_factory()() as s:
        voor = set(s.scalars(select(Systematiek.id).where(*eigen)))
    assert r.verwerk(taak, bijwerken.Telling("register", "CZ")) == "nieuw"
    with database.session_factory()() as s:
        for knoop in s.scalars(select(Systematiek).where(*eigen)):
            knoop.bereik = "§§ 1–2"  # zoals vóór #303
        s.commit()
    assert r.verwerk(taak, bijwerken.Telling("register", "CZ")) == "ongewijzigd"
    with database.session_factory()() as s:
        nieuw = [k for k in s.scalars(select(Systematiek).where(*eigen)) if k.id not in voor]
        assert nieuw and {k.bereik for k in nieuw} == {"čl. 1–2"}
        for knoop in reversed(nieuw):
            s.delete(knoop)
        s.execute(delete(Wettekst).where(Wettekst.wet_id == "sb/1900/3"))
        s.commit()


def test_aanvullen_netwerkfout_is_geen_mislukte_nacht(aanvullen, monkeypatch):
    """Geen antwoord van de bron telt niet mee, en na een reeks netwerkfouten gaat het stelsel over op morgen (#278)."""
    from synoptikon.importers import ris

    geprobeerd = []

    def weg(i, titel=None):
        geprobeerd.append(i)
        raise httpx.ConnectError("verbinding verbroken")

    monkeypatch.setattr(ris, "haal_op", weg)
    monkeypatch.setattr(bijwerken, "AANVULLEN_NETFOUTEN", 2)
    _vul()
    assert len(geprobeerd) == 2
    assert {p["n"] for p in bijwerken._lees_pogingen().values()} == {0}  # wel onthouden, niet geteld


def test_aanvullen_stopt_bij_de_daglimiet_zonder_poging_te_tellen(aanvullen, monkeypatch):
    """Laat de bron vandaag niets meer toe, dan stopt het stelsel meteen; geen enkele wet geldt als mislukt (#372)."""
    from synoptikon.importers import BronVol, ris

    geprobeerd = []

    def vol(i, titel=None):
        geprobeerd.append(i)
        if len(geprobeerd) > 1:
            raise BronVol("daglimiet bereikt")
        return _g(wet_id=i)

    monkeypatch.setattr(ris, "haal_op", vol)
    r = _vul()
    assert geprobeerd == ["TEST-c", "TEST-d"] and r.rest["AT"] == 2
    assert sum(t.fouten for t in r.tellingen) == 0
    assert bijwerken._lees_pogingen() == {}


def test_aanvullen_cl_alleen_met_de_api_en_binnen_de_afbakening(monkeypatch):
    from synoptikon.importers import afbakening, leychile, leychile_register

    monkeypatch.setattr(leychile_register, "_wetten", lambda *a: {"1": ("Establece normas sobre protección al consumidor", 1997), "2": ("Modifica la ley 1", 1997)})
    lijst, haal = bijwerken._aanvullen_bron("CL")
    monkeypatch.setattr(leychile, "_sleutel", lambda: None)
    assert lijst() == [] and haal is leychile.haal_op
    monkeypatch.setattr(leychile, "_sleutel", lambda: "x")
    assert set(lijst()) == {"1", *afbakening.ERBIJ["CL"]}


def test_aanvullen_trage_wetten_vooraan_houden_de_rest_niet_tegen(aanvullen, monkeypatch):
    """Wetten die op een netwerkfout lopen komen de volgende nacht achteraan, om de beurt; ze tellen alleen mee als de
    bron in dezelfde ronde wel andere wetten gaf (#331)."""
    from synoptikon.importers import ris, ris_register

    nieuw, geprobeerd, traag = set(), [], {"TEST-c", "TEST-d"}
    monkeypatch.setattr(ris_register, "geldende_gesetze", lambda: {"TEST-a", "TEST-b", "TEST-c", "TEST-d", "TEST-e"} | nieuw)

    def haal(i, titel=None):
        geprobeerd.append(i)
        if i in traag:
            raise httpx.ReadTimeout("geen antwoord")
        return _g(wet_id=i)

    monkeypatch.setattr(ris, "haal_op", haal)

    def nacht(dag, max_fouten=2):
        geprobeerd.clear()
        monkeypatch.setattr(bijwerken, "_vandaag", lambda: dag)
        monkeypatch.setattr(bijwerken, "AANVULLEN_NETFOUTEN", max_fouten)
        _vul()
        return list(geprobeerd), {k[3:]: p["n"] for k, p in bijwerken._lees_pogingen().items()}

    assert nacht("2026-12-23") == (["TEST-c", "TEST-d"], {"TEST-c": 0, "TEST-d": 0})  # stopt vóór e
    nieuw.add("TEST-aa")
    assert nacht("2026-12-23", 1) == (["TEST-aa", "TEST-e", "TEST-c"], {"TEST-c": 0, "TEST-d": 0})  # zelfde dag: telt niet
    nieuw.add("TEST-ab")
    assert nacht("2026-12-24") == (["TEST-ab", "TEST-c", "TEST-d"], {"TEST-c": 1, "TEST-d": 1})
    assert nacht("2026-12-25", 1) == (["TEST-c"], {"TEST-c": 1, "TEST-d": 1})  # niets gelukt: telt niet
    nieuw.add("TEST-f")
    assert nacht("2026-12-26", 1) == (["TEST-f", "TEST-d"], {"TEST-c": 1, "TEST-d": 2})  # d is nu aan de beurt
    nieuw.add("TEST-g")
    assert nacht("2026-12-27") == (["TEST-g", "TEST-c", "TEST-d"], {"TEST-c": 2})
    with database.session() as s:
        assert "geen antwoord" in s.get(ZonderTekst, ("AT", "TEST-d")).titel


def test_riksdagen_lijst_herhaalt_een_jaar(monkeypatch):
    from synoptikon.importers import riksdagen

    pogingen = []

    def lijst(c, jaar, p):
        pogingen.append(jaar)
        if jaar == 1915 and pogingen.count(1915) == 1:
            raise httpx.RemoteProtocolError("verbroken")
        docs = [{"dok_id": "sfs-1915-218", "titel": "Lag (1915:218) om avtal", "beteckning": "1915:218"}] if jaar == 1915 else []
        return {"dokumentlista": {"@traffar": str(len(docs)), "@sidor": "1", "dokument": docs}}

    monkeypatch.setattr(riksdagen, "_lijst", lijst)
    monkeypatch.setattr(riksdagen.time, "sleep", lambda s: None)
    assert riksdagen.geldende_wetten() == {"sfs-1915-218"}
    assert pogingen.count(1915) == 2


def test_partijen_bron_in_de_nachtronde_volgt_deel(schoon, monkeypatch):
    """De nachtronde vult `Partij` op dezelfde dag als nl-verdragen; op een ander deel gaat er geen verzoek uit."""
    from pathlib import Path

    from synoptikon.importers import bwbv

    pagina = (Path(__file__).parent / "fixtures" / "verdragenbank_partijen.html").read_bytes()
    gevraagd: list[str] = []

    def antwoord(req: httpx.Request) -> httpx.Response:
        gevraagd.append(str(req.url))
        return httpx.Response(200, request=req, content=pagina)

    monkeypatch.setattr(bwbv, "client", lambda **kw: httpx.Client(transport=httpx.MockTransport(antwoord)))
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    assert "partijen" in bijwerken.BRONNEN and "partijen" in bijwerken.BRON_TAKEN
    with database.session() as s:
        s.add(Wettekst(stelsel_code="NL", wet_id="BWBV0009004", titel="Testverdrag", versie="2021-08-01",
                       verdragnummer="009004", taal="nl", kern=False))
        s.commit()
    k = bijwerken.deel_van("NL:BWBV0009004", 7)

    def ronde(deel):
        return bijwerken.Ronde(database.session_factory(), bronnen=["partijen"], stelsels=["NL"], deel=(deel, 7),
                               melder=lambda t: None).draai()

    try:
        t = ronde(k)[0]
        assert (t.bron, t.stelsel, t.gecontroleerd, t.nieuw, t.fouten) == ("partijen", "NL", 1, 4, 0)
        assert gevraagd == [bwbv.URL.format(nr="009004")]
        t = ronde(k)[0]
        assert (t.nieuw, t.gewijzigd, t.fouten) == (0, 0, 0)
        gevraagd.clear()
        ronde(k % 7 + 1)
        assert bwbv.URL.format(nr="009004") not in gevraagd
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.wet_id.like("BWBV0009004%")))
            s.commit()


def test_au_acts_zonder_tekst_door_een_doc_worden_vrijgegeven(schoon, monkeypatch):
    with database.session() as s:
        s.merge(ZonderTekst(stelsel_code="AU", wet_id="TEST-AU-DOC", titel="overgeslagen na 3 nachten: BadZipFile: File is not a zip file"))
        s.merge(ZonderTekst(stelsel_code="AU", wet_id="TEST-AU-DOC2", titel="overgeslagen na 3 nachten: KeyError: \"There is no item named 'word/document.xml'\""))
        s.merge(ZonderTekst(stelsel_code="AU", wet_id="TEST-AU-ANDERS", titel="overgeslagen na 3 nachten: ValueError: iets anders"))
        s.commit()
    r = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], melder=lambda t: None)
    bijwerken._au_doc_vrijgeven(r)
    with database.session() as s:
        assert s.get(ZonderTekst, ("AU", "TEST-AU-DOC")) is None
        assert s.get(ZonderTekst, ("AU", "TEST-AU-DOC2")) is None
        assert s.get(ZonderTekst, ("AU", "TEST-AU-ANDERS")) is not None


def test_mtdsg_bron_in_de_nachtronde_volgt_deel_en_droog(schoon, monkeypatch):
    """`mtdsg` draait op één dag van de --deel-cyclus, niet in --droog, en telt wat de importer teruggeeft (geen netwerk)."""
    from synoptikon.importers import mtdsg

    aanroepen: list[int | None] = []

    def nep(db, limiet=None, melding=print, c=None, teksten=False):
        aanroepen.append(limiet)
        return mtdsg.Resultaat(bekeken=5, nieuw=2, bijgewerkt=3, partijen=40)

    monkeypatch.setattr(mtdsg, "importeer", nep)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    assert "mtdsg" in bijwerken.BRONNEN and "mtdsg" in bijwerken.BRON_TAKEN
    assert bijwerken.BRONNEN.index("mtdsg") < bijwerken.BRONNEN.index("aanvullen")
    k = bijwerken.deel_van("UN:mtdsg", 7)

    def ronde(**kw):
        return bijwerken.Ronde(database.session_factory(), bronnen=["mtdsg"], melder=lambda t: None, **kw).draai()

    t = ronde(deel=(k, 7), limiet=9)[0]
    assert (t.bron, t.stelsel, t.gecontroleerd, t.nieuw, t.gewijzigd, t.fouten) == ("mtdsg", "UN", 5, 2, 3, 0)
    assert aanroepen == [9]
    ronde(deel=(k % 7 + 1, 7))  # ander deel: niet aan de beurt
    ronde(droog=True)  # droog: bron getoond, importer niet aangeroepen
    assert aanroepen == [9]
    with database.session() as s:
        log = s.scalars(select(Bijwerking).where(Bijwerking.bron == "mtdsg")).all()
    assert [(b.stelsel, b.nieuw) for b in log] == [("UN", 2)]


def test_aanvullen_begint_bij_wat_het_verst_achterloopt(schoon):
    """CL eerst (daglimiet), dan de laagste dekking; zonder meting achteraan. Anders komt IT nooit aan de beurt."""
    from synoptikon.models import Dekking

    codes = ("CL", "AT", "IT", "EN")
    with database.session() as s:
        for c in codes:
            s.merge(Dekking(stelsel_code=c, methode="register", totaal=100, aanwezig={"CL": 50, "AT": 90, "IT": 1, "EN": 5}[c]))
        s.commit()
    try:
        ronde = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], melder=lambda t: None)
        volgorde = bijwerken._aanvul_volgorde(ronde)
        assert sorted(volgorde) == sorted(bijwerken.AANVULLEN_STELSELS)
        assert [c for c in volgorde if c in codes] == ["CL", "IT", "EN", "AT"]
    finally:
        with database.session() as s:
            for c in codes:
                s.delete(s.get(Dekking, c))
            s.commit()


def test_it_nieuwste_wetten_eerst(monkeypatch):
    from types import SimpleNamespace

    from synoptikon.importers import normattiva_register

    urns = {"urn:nir:stato:decreto.legislativo:1948-01-05;16", "urn:nir:stato:legge:2024-03-01;30", "urn:nir:stato:legge:1990-08-07;241"}
    monkeypatch.setattr(normattiva_register, "afgebakend", lambda: SimpleNamespace(binnen=urns))
    assert [u.rsplit(":", 1)[-1][:4] for u in bijwerken._aanvullen_bron("IT")[0]()] == ["2024", "1990", "1948"]


def test_aanvullen_geeft_elk_stelsel_een_beurt(aanvullen, monkeypatch):
    """Een groot stelsel houdt de andere niet tegen: na `AANVULLEN_BEURT_MIN` is het volgende aan de beurt (#467)."""
    klok = [1000.0]
    monkeypatch.setattr(bijwerken.time, "monotonic", lambda: klok[0])
    monkeypatch.setattr(bijwerken, "_aanvul_volgorde", lambda r: ["AT", "DK"])
    monkeypatch.setattr(bijwerken, "_aanvullen_bron", lambda st: (lambda: [f"T-{st}-{n}" for n in range(3)], lambda i: _g(wet_id=i)))
    ronde = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["AT", "DK"], melder=lambda t: None)
    volgorde = []
    for taak in bijwerken._aanvullen(ronde):
        volgorde.append(taak.wet_id)
        klok[0] += 11 * 60  # twee wetten per beurt van twintig minuten
    assert volgorde == ["T-AT-0", "T-AT-1", "T-DK-0", "T-DK-1", "T-AT-2", "T-DK-2"]


# --- aanvullen: EE en LU (#468) ---------------------------------------------------------

@pytest.mark.parametrize("stelsel", ["EE", "LU"])
def test_aanvullen_ee_lu_nieuw_en_daarna_alleen_bij_een_andere_stand(schoon, monkeypatch, stelsel):
    from synoptikon.importers import legilux, legilux_register, register, riigiteataja, riigiteataja_register

    buiten = "9990001"
    kern = next(w.id for w in register.WETTEN if w.stelsel == stelsel)
    nu = {"stand": "101"}
    gehaald = []

    def haal(i, *a, **kw):
        gehaald.append(i)
        g = _g(wet_id=i, versie=nu["stand"])
        g.bron_url = riigiteataja.WEB.format(id=nu["stand"]) if stelsel == "EE" else "https://legilux.public.lu/x"
        return g

    if stelsel == "EE":
        monkeypatch.setattr(riigiteataja_register, "stand", lambda: {buiten: nu["stand"], kern: "1"})
        monkeypatch.setattr(riigiteataja, "haal_op", haal)
    else:
        monkeypatch.setattr(legilux_register, "stand",
                            lambda: {i: legilux_register.Stand("u", nu["stand"], None, "f") for i in (buiten, kern)})
        monkeypatch.setattr(legilux, "haal_stand", haal)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    monkeypatch.setattr(ruimte, "data_gb", lambda: 1.0)
    bijwerken._aanvullen_bestand().unlink(missing_ok=True)

    def ronde():
        bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=[stelsel], melder=lambda t: None).draai()

    try:
        ronde()
        assert gehaald == [buiten]  # de kernwet loopt via `register`
        ronde()
        assert gehaald == [buiten]  # zelfde stand: geen verzoek
        nu["stand"] = "102"
        ronde()
        assert gehaald == [buiten, buiten]
        ronde()  # zelfde tekst onder een nieuw nummer: vastgelegd, dus niet elke nacht opnieuw
        assert gehaald == [buiten, buiten]
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == stelsel, Wettekst.wet_id == buiten))
            s.commit()
        bijwerken._aanvullen_bestand().unlink(missing_ok=True)


# --- aanvullen: LT (#468) ---------------------------------------------------------------

def test_aanvullen_lt_nieuwe_wet_zonder_artikelen_wordt_overgeslagen(schoon, monkeypatch):
    from synoptikon.importers import lt, lt_register, register

    nieuw, leeg = "TAR.TEST000001", "TAR.TEST000002"
    kern = next(w.id for w in register.WETTEN if w.stelsel == "LT")
    gehaald = []

    def haal(i, *a, **kw):
        gehaald.append(i)
        g = _g(wet_id=i, versie="2026-01-01")
        if i == leeg:
            g.artikelen = []
        return g

    monkeypatch.setattr(lt_register, "geldende_wetten", lambda *a, **kw: {nieuw, leeg, kern})
    monkeypatch.setattr(lt, "haal_op", haal)
    monkeypatch.setattr(ruimte, "controleer", lambda: None)
    monkeypatch.setattr(ruimte, "data_gb", lambda: 1.0)
    bijwerken._aanvullen_bestand().unlink(missing_ok=True)
    try:
        bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["LT"], melder=lambda t: None).draai()
        assert nieuw in gehaald and kern not in gehaald  # de kernwet loopt via `register`
        with database.session() as s:
            assert s.execute(select(Wettekst).where(Wettekst.stelsel_code == "LT", Wettekst.wet_id == nieuw)).first()
            assert not s.execute(select(Wettekst).where(Wettekst.stelsel_code == "LT", Wettekst.wet_id == leeg)).first()
    finally:
        with database.session() as s:
            s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "LT", Wettekst.wet_id.in_([nieuw, leeg])))
            s.commit()
        bijwerken._aanvullen_bestand().unlink(missing_ok=True)


def test_ee_kernwet_met_nieuw_aktnummer_wordt_opnieuw_opgehaald_onder_dezelfde_sleutel(monkeypatch):
    """#479: de register-bron haalt een Estse kernwet op met het geldende aktnummer, de sleutel blijft het oude."""
    from synoptikon.importers import register, riigiteataja, riigiteataja_register

    w = next(x for x in register.WETTEN if x.stelsel == "EE")
    gezien = []
    monkeypatch.setattr(riigiteataja_register, "stand", lambda: {w.id: "999999999999"})
    monkeypatch.setattr(riigiteataja, "haal_op", lambda wet_id, titel=None, akt=None: gezien.append((wet_id, akt)))
    taak = bijwerken._register_taak(w)
    taak.ophalen()
    assert taak.sleutel == f"EE:{w.id}" and taak.wet_id == w.id
    assert gezien == [(w.id, "999999999999")]

    def stuk():
        raise RuntimeError("geen lijst")

    monkeypatch.setattr(riigiteataja_register, "stand", stuk)
    bijwerken._register_taak(w).ophalen()
    assert gezien[-1] == (w.id, None)
