"""RVE: verdragen van de Raad van Europa uit de BWBV-reeks (#80)."""
import re
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import delete, select

from synoptikon import db as database
from synoptikon.importers import bijwerken, bwb, bwbv, register, rve, store
from synoptikon.models import Wettekst
from synoptikon.services import dekking

FIX = Path(__file__).parent / "fixtures"
EVRM = (FIX / "bwbv_evrm.xml").read_bytes()
URL = "https://repository.officiele-overheidspublicaties.nl/bwb/BWBV0001000/evrm.xml"
SRU = f"""<searchRetrieveResponse xmlns="http://docs.oasis-open.org/ns/search-ws/sruResponse"
 xmlns:dcterms="http://purl.org/dc/terms/" xmlns:b="http://standaarden.overheid.nl/bwb/terms/"><records><record>
 <dcterms:identifier>BWBV0001000</dcterms:identifier><dcterms:title>EVRM</dcterms:title><dcterms:type>verdrag</dcterms:type>
 <b:geldigheidsperiode_startdatum>2021-08-01</b:geldigheidsperiode_startdatum><b:locatie_toestand>{URL}</b:locatie_toestand>
 </record></records></searchRetrieveResponse>""".encode()


def _antwoord(req: httpx.Request) -> httpx.Response:
    if req.url.host == "zoekservice.overheid.nl":  # de zoekdienst antwoordt met 406 en toch de XML
        return httpx.Response(406, request=req, content=SRU)
    if str(req.url) == URL:
        return httpx.Response(200, request=req, content=EVRM)
    if str(req.url) == bwbv.URL.format(nr="005132"):
        return httpx.Response(200, request=req, content=(FIX / "verdragenbank_partijen.html").read_bytes())
    return httpx.Response(404, request=req)


def _client(**kw) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(_antwoord), **kw)


def test_koppeltabel():
    v = list(rve.VERDRAGEN.values())
    assert len(v) == len(rve.TABEL.strip().splitlines()) == 233  # geen dubbele CETS-nummers
    assert all(re.fullmatch(r"\d{3}[A-Z]?", x.cets) and x.titel and date.fromisoformat(x.datum) for x in v)
    met = [x for x in v if x.bwbv]
    assert len(met) == len({x.bwbv for x in met}) == len({x.verdragnummer for x in met}) == 153
    assert all(re.fullmatch(r"BWBV\d{7}", x.bwbv) and re.fullmatch(r"\d{6}", x.verdragnummer) and x.talen for x in met)
    assert not [x for x in v if not x.bwbv and (x.verdragnummer or x.talen)]
    assert (rve.VERDRAGEN["cets/005"].bwbv, rve.VERDRAGEN["cets/005"].datum) == ("BWBV0001000", "1950-11-04")


def test_register_per_taal():
    per = {w.id: w for w in register.WETTEN if w.stelsel == "RVE"}
    assert len(per) == 154
    assert (per["cets/005"].wet, per["cets/005"].taal) == ("ECHR", "en")
    assert (per["cets/148.fr"].wet, per["cets/148.fr"].taal) == ("CETS 148", "fr") and "cets/148" not in per  # geen Engels
    assert (per["cets/226"].wet, per["cets/226.fr"].wet) == ("CETS 226", "CETS 226 (fr)")
    assert bijwerken._register_taak(per["cets/148.fr"]).taal == "fr"


def test_taalversie_en_controle_op_verdragnummer(monkeypatch):
    g = rve.parse(EVRM, "cets/005", URL)
    assert (g.wet_id, g.verdragnummer) == ("cets/005", "005132")
    assert g.titel == "Convention for the Protection of Human Rights and Fundamental Freedoms"
    engels = next(x for t, _s, x in bwb.parse_verdrag(EVRM, "x") if t == "en")
    assert [a.tekst for a in g.artikelen] == [a.tekst for a in engels.artikelen] and g.artikelen
    with pytest.raises(RuntimeError, match="geen tekst in taal 'fr'"):
        rve.parse(EVRM, "cets/005.fr")
    with pytest.raises(RuntimeError, match="hoort bij verdrag 005132"):
        rve.parse(EVRM, "cets/108")
    for fout in ("cets/060", "cets/999", "BWBV0001000"):  # niet in het BWB, onbekend, verkeerde vorm
        with pytest.raises(ValueError):
            rve.verdrag(fout)


def _art(nr: str, tekst: str) -> str:
    return f"<artikel><kop><label>Article</label><nr>{nr}</nr></kop><al>{tekst}</al></artikel>"


HANDVEST = f"""<wetgeving verdragnummer="009053" inwerkingtreding="1980-05-22"><verdrag xml:lang="en">
<verdragtekst><kop><titel>European Social Charter</titel></kop><wettekst>
 <titeldeel><kop><label>PART</label><nr>I</nr></kop>{_art("1", "Beginsel.")}{_art("2", "Alleen in deel I en II.")}</titeldeel>
 <titeldeel><kop><label>PART</label><nr>II</nr></kop><structuurtekst><al>The Parties undertake:</al></structuurtekst>
  {_art("1", "Verplichting.")}{_art("2", "Tweede.")}</titeldeel>
 <titeldeel><kop><label>PART</label><nr>III</nr></kop>{_art("20", "Slot.")}</titeldeel></wettekst></verdragtekst>
<verdragtekst><kop><titel>Protocol to the Charter</titel></kop><wettekst>{_art("1", "Van het protocol.")}</wettekst></verdragtekst>
<verdragtekst><kop><label>APPENDIX</label><nr>II</nr><titel>Tarieven</titel></kop><vrije-tekst><tekst>
 <tussenkop>Lijst</tussenkop><table><tgroup><tbody><row><entry><al>A</al></entry><entry><al>1</al></entry></row></tbody></tgroup>
 </table></tekst></vrije-tekst></verdragtekst>
<verdragtekst><kop><titel>Annex 3</titel></kop><vrije-tekst><plaatje/></vrije-tekst></verdragtekst>
<verdragtekst><kop><titel>Rapport explicatif</titel></kop><wettekst>{_art("1", "Commentaire.")}</wettekst></verdragtekst>
</verdrag></wetgeving>""".encode()


def test_dubbele_nummers_bijlagen_en_aanhef_van_een_deel():
    g = rve.parse(HANDVEST, "cets/035")
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [
        ("Part I 1", "Beginsel."), ("Part I 2", "Alleen in deel I en II."), ("Part II", "The Parties undertake:"),
        ("1", "Verplichting."), ("2", "Tweede."), ("20", "Slot."),  # "Article 1" van het Handvest is dat uit deel II
        ("Protocol 1", "Van het protocol."), ("Appendix II", "Lijst\n\nA | 1")]  # zonder leeg plaatje en zonder rapport
    assert g.artikelen[-2].pad == "Protocol to the Charter" and g.artikelen[-1].opschrift == "APPENDIX II Tarieven"
    assert len(store._rijen(g.artikelen)) == len(g.artikelen)  # `store` bewaart van een dubbel nummer alleen het eerste


def test_haal_op_zoekt_de_geldende_toestand(monkeypatch):
    monkeypatch.setattr(rve, "client", _client)
    g = rve.haal_op("cets/005")
    assert (g.bron_url, g.wet_id) == (URL, "cets/005") and g.artikelen
    with _client() as c, pytest.raises(RuntimeError, match="geen geldende toestand"):
        bwb.geldende_toestand("BWBV0009999", c)


def test_partijen_in_een_keer_met_bwbv_en_dekking(monkeypatch):
    paginas = []

    def antwoord(req):
        paginas.append(str(req.url))
        return _antwoord(req)

    def ruim_op(s):
        s.execute(delete(Wettekst).where(Wettekst.stelsel_code == "RVE"))
        s.execute(delete(Wettekst).where(Wettekst.wet_id == "BWBV0001000"))
        s.commit()

    with database.session() as s:
        ruim_op(s)
        s.add(Wettekst(stelsel_code="NL", wet_id="BWBV0001000", titel="EVRM", versie="2021-08-01", bron_url=URL,
                       verdragnummer="005132", taal="nl", kern=False))
        store.sla_op(s, "RVE", rve.parse(EVRM, "cets/005", URL), wet="ECHR", taal="en")
        s.add(Wettekst(stelsel_code="RVE", wet_id="cets/148.fr", titel="Charte", versie="1", verdragnummer="005113", taal="fr"))
        s.commit()
    try:
        with database.session() as s, httpx.Client(transport=httpx.MockTransport(antwoord)) as c:
            r = bwbv.importeer_partijen(s, c=c, wet_ids={"BWBV0001000"}, melding=lambda _: None)
        assert (r.bekeken, r.fouten) == (1, 0) and len(paginas) == 1  # één pagina voor beide stelsels
        with database.session() as s:
            nl, en = (s.scalar(select(Wettekst).where(Wettekst.wet_id == i)) for i in ("BWBV0001000", "cets/005"))
            assert {p.stelsel_code for p in nl.partijen} == {p.stelsel_code for p in en.partijen} == {"AL", "CL", "ME", "NL"}
            assert not s.scalar(select(Wettekst).where(Wettekst.wet_id == "cets/148.fr")).partijen  # niet aan de beurt
            d = dekking.meet(s, "RVE")
            assert (d.methode, d.totaal, d.aanwezig) == ("beste_bron", 233, 2)  # cets/148.fr telt als cets/148
    finally:
        with database.session() as s:
            ruim_op(s)
